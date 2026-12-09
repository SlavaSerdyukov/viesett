import asyncio
import io
import logging
import os
import sys
import unicodedata
from dataclasses import dataclass

from pydantic import ValidationError
from pypdf import PdfReader, overwrite_configuration
from pypdf.errors import LimitReachedError

from viesett.core.config import PROJECT_ROOT
from viesett.domain.intelligence import PageText, PageTextState, TextPage


class ExtractionFailure(Exception):
    def __init__(self, code: str, *, retry: bool = False, pages: PageText | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry = retry
        self.pages = pages


@dataclass(frozen=True)
class PdfLimits:
    max_bytes: int
    max_pages: int
    max_characters: int
    max_stream_bytes: int
    timeout: float = 8


def usable_text(text: str) -> bool:
    nonspace = sum(not c.isspace() for c in text)
    invalid = sum(unicodedata.category(c) in {"Cc", "Co"} and not c.isspace() for c in text)
    return sum(c.isalnum() for c in text) >= 30 and invalid <= nonspace * 0.1


def extract_text(
    content: bytes, limits: PdfLimits, *, collect_poor_pages: bool = False
) -> PageText:
    """Called in the disposable parser process; never in the API event loop."""
    logging.getLogger("pypdf").disabled = True
    if len(content) > limits.max_bytes:
        raise ExtractionFailure("pdf_input_limit")
    overwrite_configuration(
        zlib_maximum_output_length=limits.max_stream_bytes,
        lzw_maximum_output_length=limits.max_stream_bytes,
        run_length_maximum_output_length=limits.max_stream_bytes,
        maximum_declared_stream_length=limits.max_stream_bytes,
        array_based_stream_maximum_output_length=limits.max_stream_bytes,
        stream_decoding_work_maximum_length=limits.max_stream_bytes * 4,
    )
    try:
        reader = PdfReader(io.BytesIO(content), strict=True)
        if reader.is_encrypted:
            raise ExtractionFailure("encrypted_pdf")
        if not 0 < len(reader.pages) <= limits.max_pages:
            raise ExtractionFailure("pdf_page_limit")
        pages = []
        total = 0
        for number, page in enumerate(reader.pages, 1):
            stream = page.get_contents()
            commands = stream.get_data() if stream is not None else b""
            if len(commands) > limits.max_stream_bytes:
                raise ExtractionFailure("pdf_stream_limit")
            text = unicodedata.normalize("NFC", page.extract_text() or "").replace("\r\n", "\n")
            text = text.replace("\r", "\n").replace("\x00", "")
            total += len(text)
            if total > limits.max_characters:
                raise ExtractionFailure("pdf_text_limit")
            if usable_text(text):
                pages.append(TextPage(number=number, text=text))
            elif not commands.strip() and not text.strip() and not page.get("/Annots"):
                pages.append(TextPage(number=number, text="", state=PageTextState.BLANK))
            elif collect_poor_pages:
                pages.append(TextPage(number=number, text="", state=PageTextState.NOT_PROCESSED))
            else:
                raise ExtractionFailure("ocr_required")
        if not collect_poor_pages and not any(p.text for p in pages):
            raise ExtractionFailure("ocr_required")
        return PageText(
            parser_version="pdf-text:2.0.0" if collect_poor_pages else "pdf-text:1.0.0",
            pages=pages,
        )
    except ExtractionFailure:
        raise
    except LimitReachedError:
        raise ExtractionFailure("pdf_stream_limit") from None
    except MemoryError:
        raise ExtractionFailure("parser_resource_exhausted", retry=True) from None
    except Exception:
        raise ExtractionFailure("malformed_pdf") from None


async def extract_isolated(
    content: bytes, limits: PdfLimits, *, collect_poor_pages: bool = False
) -> PageText:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "viesett.document_intelligence.worker",
        str(limits.max_bytes),
        str(limits.max_pages),
        str(limits.max_characters),
        str(limits.max_stream_bytes),
        "selective" if collect_poor_pages else "native",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        env={
            "PATH": os.defpath,
            "PYTHONPATH": str(PROJECT_ROOT / "src"),
            "PYTHONDONTWRITEBYTECODE": "1",
        },
    )
    try:
        async with asyncio.timeout(limits.timeout):
            output, _ = await process.communicate(content)
        if process.returncode != 0:
            code = output.decode("ascii", errors="ignore")
            if code not in {
                "pdf_input_limit",
                "pdf_page_limit",
                "pdf_stream_limit",
                "pdf_text_limit",
                "ocr_required",
                "encrypted_pdf",
                "malformed_pdf",
                "parser_resource_exhausted",
            }:
                code = "parser_process_failed"
            raise ExtractionFailure(
                code, retry=code in {"parser_process_failed", "parser_resource_exhausted"}
            )
        if len(output) > limits.max_characters * 12 + limits.max_pages * 100 + 1024:
            raise ExtractionFailure("pdf_text_limit")
        return PageText.model_validate_json(output)
    except TimeoutError:
        raise ExtractionFailure("parser_timeout", retry=True) from None
    except ValidationError:
        raise ExtractionFailure("parser_output_invalid", retry=True) from None
    finally:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
            assert process.stdout is not None
            while await process.stdout.read(65536):
                pass
            await process.wait()
