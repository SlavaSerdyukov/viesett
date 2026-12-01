"""Private, bounded, selective OCR. Adapters receive bytes and original page numbers."""

import asyncio
import os
import signal
import unicodedata
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from pydantic import Field, ValidationError

from viesett.core.config import Settings
from viesett.document_intelligence.pdf import (
    ExtractionFailure,
    PdfLimits,
    extract_isolated,
    usable_text,
)
from viesett.domain.base import Schema
from viesett.domain.intelligence import OCRProvenance, PageText, TextPage

MAX_OUTPUT_BYTES = 12 * 1024 * 1024


class OCRResult(Schema):
    engine: str = Field(min_length=1, max_length=80)
    version: str = Field(min_length=1, max_length=100)
    languages: list[str] = Field(min_length=1, max_length=3)
    pages: list[TextPage] = Field(max_length=40)


class OCRAdapter(Protocol):
    async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult: ...


class UnusableOCRText(ExtractionFailure):
    def __init__(self, total: int, read: int, usable: int, output: OCRResult) -> None:
        super().__init__("ocr_text_unusable")
        self.total_pages = total
        self.ocr_pages = read
        self.usable_ocr_pages = usable
        self.engine = output.engine
        self.engine_version = output.version


class LocalOCR:
    """Fixed CLI contract. The executable is selected by the operator, never by a request."""

    def __init__(self, executable: Path) -> None:
        self.executable = executable

    async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult:
        try:
            process = await asyncio.create_subprocess_exec(
                str(self.executable),
                *(str(page) for page in pages),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
            )
        except OSError:
            raise ExtractionFailure("ocr_unavailable", retry=True) from None
        assert process.stdin and process.stdout

        async def send() -> None:
            assert process.stdin
            try:
                process.stdin.write(content)
                await process.stdin.drain()
            except (BrokenPipeError, ConnectionResetError):
                pass
            finally:
                process.stdin.close()

        async def receive() -> bytes:
            assert process.stdout
            output = bytearray()
            while chunk := await process.stdout.read(65536):
                if len(output) + len(chunk) > MAX_OUTPUT_BYTES:
                    raise ExtractionFailure("ocr_text_limit")
                output.extend(chunk)
            return bytes(output)

        sender = asyncio.create_task(send())
        try:
            output = await receive()
            await sender
            if await process.wait() != 0:
                code = output.decode("ascii", errors="ignore")
                if code not in {
                    "ocr_page_limit",
                    "ocr_text_limit",
                    "ocr_pixel_limit",
                    "ocr_render_failed",
                    "ocr_languages_unavailable",
                    "ocr_engine_failed",
                }:
                    code = "ocr_engine_failed"
                raise ExtractionFailure(code, retry=code == "ocr_engine_failed")
            try:
                return OCRResult.model_validate_json(output)
            except ValidationError:
                raise ExtractionFailure("ocr_output_invalid") from None
        finally:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            # Drain without accumulating output. wait() alone can hang on a full pipe.
            while await process.stdout.read(65536):
                pass
            await process.wait()


async def read_document(
    content: bytes, config: Settings, *, ocr: OCRAdapter | None = None
) -> PageText:
    adapter = ocr or (LocalOCR(config.ocr_executable) if config.ocr_executable else None)
    limits = PdfLimits(
        config.max_upload_bytes,
        config.pdf_max_pages,
        config.pdf_max_characters,
        config.pdf_max_stream_bytes,
        config.pdf_timeout_seconds,
    )
    native = await extract_isolated(content, limits, collect_poor_pages=adapter is not None)
    needed = tuple(page.number for page in native.pages if page.needs_ocr)
    if not needed or adapter is None:
        return native
    if len(needed) > config.ocr_max_pages:
        raise ExtractionFailure("ocr_page_limit")
    try:
        async with asyncio.timeout(config.ocr_timeout_seconds):
            output = await adapter.recognize(content, needed)
    except TimeoutError:
        raise ExtractionFailure("ocr_timeout", retry=True) from None
    if tuple(sorted(page.number for page in output.pages)) != needed:
        raise ExtractionFailure("ocr_output_invalid")
    recognized = {
        page.number: unicodedata.normalize("NFC", page.text)
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\x00", "")
        for page in output.pages
    }
    # Keep every usable native page and accept OCR text only after the same quality check.
    # A remaining unreadable image page keeps the whole run in OCR_REQUIRED.
    usable = sum(usable_text(value) for value in recognized.values())
    if usable != len(needed):
        raise UnusableOCRText(len(native.pages), len(needed), usable, output)
    pages = [
        TextPage(number=page.number, text=recognized[page.number])
        if page.number in recognized
        else page
        for page in native.pages
    ]
    if sum(len(page.text) for page in pages) > limits.max_characters:
        raise ExtractionFailure("ocr_text_limit")
    return PageText(
        parser_version="pdf-text+ocr:1.0.0",
        pages=pages,
        ocr=OCRProvenance(
            engine=output.engine,
            version=output.version,
            languages=output.languages,
            pages=list(needed),
            created_at=datetime.now(UTC),
        ),
    )
