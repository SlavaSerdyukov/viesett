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


async def verify_scale(config: Settings, body_font: str, scale_font: str) -> None:
    """Render a fictional certificate twice. Only the pointer changes."""
    width, height = 1600, 2250
    image = Image.new("L", (width, height), "white")
    draw = ImageDraw.Draw(image)
    body = ImageFont.truetype(body_font, 37)
    letters = ImageFont.truetype(scale_font, 30)
    draw.multiline_text(
        (180, 175),
        "Energieprestatiecertificaat\nResidentiële eenheid\nTeststraat 42, 9000 Gent\n"
        "Woning\nCertificaatnummer: DEMO-2026",
        font=body,
        fill=0,
        spacing=15,
    )
    draw.text((180, 1085), "Energielabel", font=body, fill=0)
    draw.text((180, 1143), "415 kWh / (m2 jaar)", font=body, fill=0)
    draw.text((180, 1390), "Gemiddelde energiescore", font=body, fill=0)
    bar = 1225
    for i, label in enumerate(("F", "E", "D", "C", "B", "A", "A+")):
        x = round((106 + i * 112) * 1.6)
        draw.rectangle((x, bar, x + 173, bar + 80), fill=120)
        draw.text((x + 87, bar + 40), label, fill=255, font=letters, anchor="mm")
    for marked in (False, True):
        if marked:
            draw.polygon([(421, bar - 26), (449, bar - 26), (437, bar - 1), (433, bar - 1)], fill=0)
        packet = await read_document(image_pdf(image.tobytes(), width, height), config)
        assert packet.pages[0].state == PageTextState.OCR_TEXT
        fields = extract_fields(packet, AnalysisKind.EPC)
        assert [f.value for f in fields if f.key == "document.epc.energy_score"] == [415]
        grades = [f for f in fields if f.key == "document.epc.label"]
        assert [f.value for f in grades] == (["E"] if marked else [])
        if marked:
            assert grades[0].page == 1 and grades[0].section


async def verify(font_name: str | None, scale_font: str | None = None) -> None:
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
    if scale_font and font_name:
        await verify_scale(config, font_name, scale_font)
    print(
        json.dumps(
            {
                "platform": sys.platform,
                "engine": pages.ocr.version,
                "pages": pages.ocr.pages,
                "language_models": pages.ocr.languages,
                "fields": len(fields),
                "marked_and_unmarked_scale": bool(scale_font and font_name),
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font")
    parser.add_argument("--scale-font", help="Opt in to the scale check with a bold TrueType font")
    args = parser.parse_args()
    if args.scale_font and not args.font:
        parser.error("--scale-font also requires a regular --font for the synthetic cover")
    asyncio.run(verify(args.font, args.scale_font))
