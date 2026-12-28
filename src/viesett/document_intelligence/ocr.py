"""Private, bounded, selective OCR. Adapters receive bytes and original page numbers."""

import asyncio
import os
import signal
import sys
import unicodedata
from collections.abc import Awaitable, Callable
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from pydantic import Field, ValidationError

from viesett.core.config import PROJECT_ROOT, Settings
from viesett.document_intelligence.pdf import (
    ExtractionFailure,
    PdfLimits,
    extract_isolated,
    usable_text,
)
from viesett.document_intelligence.process_health import ocr_interruption, oom_kill_count
from viesett.domain.base import Schema
from viesett.domain.intelligence import OCRProvenance, PageText, PageTextState, TextPage
from viesett.domain.jobs import OCR_OPERATIONAL_FAILURES

# Only a worker has an active job to notify. The isolated parser and offline
# evaluations never acquire a database connection.
ocr_started: ContextVar[Callable[[], Awaitable[None]] | None] = ContextVar(
    "ocr_started", default=None
)

MAX_OUTPUT_BYTES = 12 * 1024 * 1024
PROCESSING_VERSION = "pdf-reading:2.0.0"
RASTER_FAILURES = {"ocr_render_failed", "ocr_pixel_limit", *OCR_OPERATIONAL_FAILURES}


def operational_ocr_reason(codes: set[str | None]) -> str | None:
    return next((code for code in OCR_OPERATIONAL_FAILURES if code in codes), None)


def operational_ocr_failure(pages: PageText) -> ExtractionFailure | None:
    reason = operational_ocr_reason({page.failure_code for page in pages.pages})
    return ExtractionFailure(reason, retry=OCR_OPERATIONAL_FAILURES[reason]) if reason else None


class OCRResult(Schema):
    engine: str = Field(min_length=1, max_length=80)
    version: str = Field(min_length=1, max_length=100)
    languages: list[str] = Field(min_length=1, max_length=3)
    pages: list[TextPage] = Field(max_length=40)


class OCRAdapter(Protocol):
    async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult: ...


class LocalOCR:
    """Fixed CLI contract. The executable is selected by the operator, never by a request."""

    def __init__(self, executable: Path | tuple[str, ...]) -> None:
        self.command = (str(executable),) if isinstance(executable, Path) else executable

    async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult:
        oom_before = await asyncio.to_thread(oom_kill_count)
        try:
            process = await asyncio.create_subprocess_exec(
                *self.command,
                *(str(page) for page in pages),
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                start_new_session=True,
                env={
                    "PATH": "/usr/bin:/bin",
                    "LC_ALL": "C",
                    "PYTHONPATH": str(PROJECT_ROOT / "src"),
                    "OMP_THREAD_LIMIT": "1",
                },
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
        exited = False
        try:
            output = await receive()
            await sender
            returncode = await process.wait()
            # A signalled adapter can leave a raster child in its group.
            exited = returncode >= 0
            if returncode < 0:
                reason = ocr_interruption(returncode, oom_before)
                raise ExtractionFailure(reason, retry=OCR_OPERATIONAL_FAILURES[reason])
            if returncode:
                code = output.decode("ascii", errors="ignore")
                if code not in {
                    "ocr_page_limit",
                    "ocr_text_limit",
                    "ocr_pixel_limit",
                    "ocr_render_failed",
                    *OCR_OPERATIONAL_FAILURES,
                }:
                    code = "ocr_engine_failed"
                raise ExtractionFailure(code, retry=OCR_OPERATIONAL_FAILURES.get(code, False))
            try:
                return OCRResult.model_validate_json(output)
            except ValidationError:
                raise ExtractionFailure("ocr_output_invalid") from None
        finally:
            sender.cancel()
            await asyncio.gather(sender, return_exceptions=True)
            if not exited:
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
    adapter = ocr or configured_ocr(config)
    limits = PdfLimits(
        config.max_upload_bytes,
        config.pdf_max_pages,
        config.pdf_max_characters,
        config.pdf_max_stream_bytes,
        config.pdf_timeout_seconds,
    )
    native = await extract_isolated(content, limits, collect_poor_pages=True)
    needed = tuple(
        page.number for page in native.pages if page.state == PageTextState.NOT_PROCESSED
    )
    if adapter is None or not needed:
        return usable_or_raise(native, "ocr_required")
    if len(needed) > config.ocr_max_pages:
        return usable_or_raise(native, "ocr_page_limit")
    if notify := ocr_started.get():
        await notify()
    try:
        async with asyncio.timeout(config.ocr_timeout_seconds):
            output = await adapter.recognize(content, needed)
        return merge_ocr(native, needed, output, limits)
    except TimeoutError:
        code, retry = "ocr_timeout", True
    except ExtractionFailure as failure:
        if failure.pages is not None:
            raise
        code, retry = failure.code, failure.retry
    for page in native.pages:
        if page.number in needed:
            page.state, page.failure_code, page.ocr_attempted = PageTextState.FAILED, code, True
    return usable_or_raise(native, code, retry=retry)


def configured_ocr(config: Settings) -> OCRAdapter | None:
    if config.ocr_executable:
        return LocalOCR(config.ocr_executable)
    if config.ocr_portable:
        return LocalOCR(
            (
                sys.executable,
                "-m",
                "viesett.document_intelligence.portable_ocr",
                str(config.ocr_tessdata_path),
                str(config.ocr_raster_timeout_seconds),
                str(config.ocr_max_side),
                str(config.ocr_max_pixels),
                str(config.ocr_max_text_bytes),
                str(config.max_upload_bytes),
            )
        )
    return None


def usable_or_raise(pages: PageText, code: str, *, retry: bool = False) -> PageText:
    if any(page.text for page in pages.pages):
        return pages
    raise ExtractionFailure(code, retry=retry, pages=pages)


def merge_ocr(
    native: PageText, needed: tuple[int, ...], output: OCRResult, limits: PdfLimits
) -> PageText:
    if tuple(sorted(page.number for page in output.pages)) != needed:
        raise ExtractionFailure("ocr_output_invalid")
    recognized = {page.number: page for page in output.pages}
    pages = []
    for page in native.pages:
        candidate = recognized.get(page.number)
        if candidate is None:
            pages.append(page)
            continue
        value = unicodedata.normalize("NFC", candidate.text)
        value = value.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
        good = usable_text(value) and candidate.state not in {
            PageTextState.FAILED,
            PageTextState.NOT_PROCESSED,
        }
        state = (
            PageTextState.OCR_TEXT
            if good
            else candidate.state
            if candidate.state in {PageTextState.FAILED, PageTextState.NOT_PROCESSED}
            else PageTextState.UNREADABLE
        )
        pages.append(
            TextPage(
                number=page.number,
                text=value if good else "",
                scale_label=candidate.scale_label if good and page.number == 1 else None,
                state=state,
                ocr_attempted=state != PageTextState.NOT_PROCESSED,
                failure_code=(
                    candidate.failure_code
                    if candidate.failure_code in RASTER_FAILURES
                    else "ocr_engine_failed"
                )
                if state in {PageTextState.FAILED, PageTextState.NOT_PROCESSED}
                else None,
            )
        )
    if sum(len(page.text) for page in pages) > limits.max_characters:
        raise ExtractionFailure("ocr_text_limit")
    result = PageText(
        parser_version="pdf-text+ocr:2.0.0",
        pages=pages,
        ocr=OCRProvenance(
            engine=output.engine,
            version=output.version,
            languages=output.languages,
            pages=[page.number for page in pages if page.state == PageTextState.OCR_TEXT],
            created_at=datetime.now(UTC),
        ),
    )
    failure = operational_ocr_failure(result)
    if failure:
        return usable_or_raise(result, failure.code, retry=failure.retry)
    codes = {page.failure_code for page in pages}
    reason = next(
        (code for code in ("ocr_pixel_limit", "ocr_render_failed") if code in codes),
        "ocr_text_unusable",
    )
    return usable_or_raise(result, reason)
