import asyncio
import signal
import sys
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from tests.document_fixtures import ELECTRICAL, text_pdf
from tests.test_m7_documents import DoubleOCR
from viesett.core.config import Settings
from viesett.document_intelligence.classification import classify, require_classification_context
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.ocr import LocalOCR, OCRResult, read_document
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.process_health import ocr_interruption
from viesett.document_intelligence.quality import assess_quality
from viesett.domain.intelligence import (
    AnalysisKind,
    AssociationStatus,
    ExtractionQuality,
    ExtractionStatus,
    PageTextState,
    TextPage,
)


async def test_partial_ocr_retains_original_pages_and_readability(settings: Settings) -> None:
    class MixedOCR:
        async def recognize(self, _content: bytes, pages: tuple[int, ...]) -> OCRResult:
            assert pages == (1, 3, 4)
            return OCRResult(
                engine="fixture",
                version="1",
                languages=["nld", "fra"],
                pages=[
                    TextPage(number=1, text="short"),
                    TextPage(number=3, text=ELECTRICAL),
                    TextPage(
                        number=4,
                        text="",
                        state=PageTextState.FAILED,
                        failure_code="ocr_render_failed",
                    ),
                ],
            )

    content = text_pdf(
        "scan", "A somewhat longer native note about this fictional property.", "scan", "scan"
    )
    pages = await read_document(
        content, settings.model_copy(update={"max_upload_bytes": 100_000}), ocr=MixedOCR()
    )
    assert [page.number for page in pages.pages] == [1, 2, 3, 4]
    assert [page.state for page in pages.pages] == [
        PageTextState.UNREADABLE,
        PageTextState.NATIVE_TEXT,
        PageTextState.OCR_TEXT,
        PageTextState.FAILED,
    ]
    assert pages.pages[0].text == "" and pages.pages[0].ocr_attempted
    states = pages.readings()
    assert states[0].ocr_engine == "fixture" and states[2].character_count > 100
    assert states[1].ocr_engine is None and not states[1].ocr_attempted
    assert states[3].failure_code == "ocr_render_failed"
    assert pages.ocr and pages.ocr.pages == [3]
    kind = classify(pages).predicted_kind
    assert kind == AnalysisKind.ELECTRICAL_INSPECTION
    fields = extract_fields(pages, kind)
    assert fields and all(field.page == 3 for field in fields)
    assert assess_quality(
        kind,
        ExtractionStatus.READY,
        {f.key for f in fields},
        AssociationStatus.MATCHED,
        unreadable_pages=2,
    ) == (ExtractionQuality.PARTIAL, [])


async def test_blank_separator_does_not_trigger_ocr_or_reduce_quality(settings: Settings) -> None:
    writer = PdfWriter()
    writer.append(PdfReader(BytesIO(text_pdf(ELECTRICAL))))
    writer.add_blank_page(width=595, height=842)
    output = BytesIO()
    writer.write(output)
    mock = DoubleOCR()
    pages = await read_document(
        output.getvalue(), settings.model_copy(update={"max_upload_bytes": 100_000}), ocr=mock
    )
    assert not mock.called and pages.pages[-1].state == PageTextState.BLANK
    kind = classify(pages).predicted_kind
    fields = extract_fields(pages, kind)
    assert assess_quality(
        kind,
        ExtractionStatus.READY,
        {f.key for f in fields},
        AssociationStatus.MATCHED,
    ) == (ExtractionQuality.COMPLETE, [])


async def test_unreadable_cover_needs_context_for_unsupported_decision(settings: Settings) -> None:
    settings = settings.model_copy(update={"max_upload_bytes": 100_000})
    insufficient = await read_document(
        text_pdf("scan", "A tiny but legible note with a few generic words."), settings
    )
    assert not insufficient.pages[0].ocr_attempted
    kind = classify(insufficient).predicted_kind
    assert kind == AnalysisKind.UNKNOWN
    with pytest.raises(ExtractionFailure, match="ocr_insufficient_context"):
        require_classification_context(insufficient, kind)
    narrative = (
        "A collection of fictional planning notes and sketches. "
        "These pages contain narrative notes without a supported certificate or report heading. "
        "The paragraphs are readable and do not describe an analyzed property."
    )
    enough = await read_document(text_pdf("scan", narrative), settings)
    kind = classify(enough).predicted_kind
    require_classification_context(enough, kind)
    assert assess_quality(
        kind, ExtractionStatus.READY, set(), AssociationStatus.UNVERIFIED, unreadable_pages=1
    ) == (ExtractionQuality.UNSUPPORTED, [])


@pytest.mark.parametrize(
    "signal_number,before,after,reason",
    [
        (signal.SIGKILL, None, 2, "ocr_process_interrupted"),
        (signal.SIGKILL, 2, 2, "ocr_process_interrupted"),
        (signal.SIGKILL, 1, 2, "ocr_resource_exhausted"),
        (signal.SIGTERM, 1, 2, "ocr_process_interrupted"),
    ],
)
def test_ocr_process_signal_requires_runtime_evidence_for_oom(
    monkeypatch: pytest.MonkeyPatch,
    signal_number: int,
    before: int | None,
    after: int,
    reason: str,
) -> None:
    monkeypatch.setattr(
        "viesett.document_intelligence.process_health.oom_kill_count", lambda: after
    )
    assert ocr_interruption(-signal_number, before) == reason


async def test_cancellation_cleans_ocr_group_even_if_leader_has_exited(tmp_path: Path) -> None:
    ready = tmp_path / "child-started"
    process = LocalOCR(
        (
            sys.executable,
            "-c",
            "import pathlib, subprocess, sys; "
            "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(20)']); "
            "pathlib.Path(sys.argv[1]).touch()",
            str(ready),
        )
    )
    task = asyncio.create_task(process.recognize(b"synthetic", (1,)))
    try:
        async with asyncio.timeout(3):
            while not ready.exists():  # noqa: ASYNC110 - the external process owns the sentinel
                await asyncio.sleep(0.01)
    finally:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 3)


async def test_ocr_resource_shortage_preserves_pages_already_read(settings: Settings) -> None:
    class Interrupted:
        async def recognize(self, _content: bytes, pages: tuple[int, ...]) -> OCRResult:
            assert pages == (1, 2, 3)
            return OCRResult(
                engine="fixture",
                version="1",
                languages=["nld"],
                pages=[
                    TextPage(number=1, text=ELECTRICAL),
                    TextPage(
                        number=2,
                        text="",
                        state=PageTextState.FAILED,
                        failure_code="ocr_resource_exhausted",
                    ),
                    TextPage(
                        number=3,
                        text="",
                        state=PageTextState.NOT_PROCESSED,
                        failure_code="ocr_resource_exhausted",
                    ),
                ],
            )

    reading = await read_document(
        text_pdf("scan", "scan", "scan"),
        settings.model_copy(update={"max_upload_bytes": 100_000}),
        ocr=Interrupted(),
    )
    assert reading.ocr and reading.ocr.pages == [1]
    assert reading.pages[1].failure_code == "ocr_resource_exhausted"
    assert reading.pages[2].state == PageTextState.NOT_PROCESSED
    assert not reading.pages[2].ocr_attempted
