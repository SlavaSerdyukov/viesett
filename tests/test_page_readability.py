from io import BytesIO

import pytest
from pypdf import PdfReader, PdfWriter

from tests.document_fixtures import ELECTRICAL, text_pdf
from tests.test_m7_documents import DoubleOCR
from viesett.core.config import Settings
from viesett.document_intelligence.classification import classify, require_classification_context
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.ocr import OCRResult, read_document
from viesett.document_intelligence.pdf import ExtractionFailure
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
