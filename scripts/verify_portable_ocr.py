"""Verify the actual PDFium and Tesseract pipeline with synthetic bytes only."""

import argparse
import asyncio
import io
import json
import sys

from PIL import Image, ImageDraw, ImageFont  # type: ignore[import-not-found]

from tests.document_fixtures import image_pdf
from viesett.core.config import Settings
from viesett.document_intelligence.classification import classify
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.ocr import read_document
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.raster import PDFiumRasterizer
from viesett.domain.intelligence import AnalysisKind, PageTextState

FIXTURE = """Verslag huishoudelijke elektrische installatie
AREI
Referentie: TEST-100 Datum controle: 08/09/2025
Controleorganisme: Fictieve Inspectie
Adres installatie: Teststraat 42, 9000 Gent
Type keuring: periodieke controle
Conclusie: conform"""


async def verify(font_name: str | None) -> None:
    config = Settings()
    assert config.ocr_portable and config.ocr_executable is None
    image = Image.new("L", (1400, 950), "white")
    font = ImageFont.truetype(font_name, 38) if font_name else ImageFont.load_default(size=38)
    ImageDraw.Draw(image).multiline_text((70, 100), FIXTURE, fill=0, font=font, spacing=24)
    pixels = image.tobytes()
    reader = PDFiumRasterizer(1200, 1_000_000)
    png = reader.render(image_pdf(pixels, 1400, 950, rotation=90), 1)
    with Image.open(io.BytesIO(png)) as rendered:
        width, height = rendered.size
        assert width < height <= 1200 and width * height <= 1_000_000
    pages = await read_document(image_pdf(pixels, 1400, 950), config)
    assert pages.pages[0].number == 1 and pages.pages[0].state == PageTextState.OCR_TEXT
    assert pages.ocr and pages.ocr.engine == "tesseract" and pages.ocr.languages == ["nld", "fra"]
    classification = classify(pages)
    assert classification.predicted_kind == AnalysisKind.ELECTRICAL_INSPECTION
    fields = extract_fields(pages, classification.predicted_kind)
    assert any(field.page == 1 and field.key == "document.electrical.address" for field in fields)
    try:
        await read_document(image_pdf(bytes([255]) * 4096, 64, 64), config)
    except ExtractionFailure as failure:
        assert failure.code == "ocr_text_unusable" and not failure.retry
    else:
        raise AssertionError("Blank scan unexpectedly produced usable OCR text")
    print(
        json.dumps(
            {
                "platform": sys.platform,
                "engine": pages.ocr.version,
                "pages": pages.ocr.pages,
                "language_models": pages.ocr.languages,
                "fields": len(fields),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font")
    asyncio.run(verify(parser.parse_args().font))
