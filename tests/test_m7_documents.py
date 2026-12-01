import asyncio
import json
import sys
from pathlib import Path
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.document_fixtures import EPC, text_pdf
from tests.helpers import attest, upload, workspace
from tests.test_document_analysis import analyze, prepare
from tests.test_property_resolution import resolve
from viesett.core.config import Settings
from viesett.db.intelligence_models import DocumentAnalysis, DocumentTextArtifact
from viesett.document_intelligence import ocr as ocr_module
from viesett.document_intelligence.classification import classify
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.ocr import LocalOCR, OCRResult, read_document
from viesett.document_intelligence.pdf import ExtractionFailure
from viesett.document_intelligence.quality import assess_quality
from viesett.domain.intelligence import (
    AnalysisKind,
    AssociationStatus,
    ExtractionQuality,
    ExtractionStatus,
    PageText,
    TextPage,
)

ELECTRICAL = """Verslag huishoudelijke elektrische installatie
AREI
Referentie: TEST-100 Datum controle: 08/09/2025
Controleorganisme: Fictieve Inspectie
Adres kantoor: Uitgeverslaan 15, 8000 Brugge
Adres installatie: Teststraat 42, 9000 - Gent Nummer teller(s): FICTIONAL
Type keuring: periodieke controle
De elektrische installatie is niet conform de voorschriften van Boek 1.
"""
ASBESTOS = """OVAM
Attestnummer : TEST-2025
Uitgegeven op : 01.02.2025
Geldig tot : 01.02.2035
Eindconclusie: Niet-asbestveilig
Asbestinventarisattest
Teststraat 42, 9000 Gent
"""
FLOOD = """OVERSTROMINGSRAPPORT  08-09-2025
Identificatie perceel en gebouwen
CaPaKey: 11001B0001/00S000
Adres: Teststraat 42, 9000 Gent
Perceelscore of P-score B
Gebouwenscore of G-score C
Ligging in Signaalgebied ja
Ligging in afgebakende oeverzone of afgebakend overstromingsgebied neen
Ligging in een risicozone voor overstromingen onbekend
A: Legenda
waterinfo.vlaanderen.be/informatieplicht
"""


def page_text(text: str) -> PageText:
    return PageText(pages=[TextPage(number=1, text=text)])


class DoubleOCR:
    def __init__(self) -> None:
        self.called: tuple[int, ...] = ()

    async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult:
        self.called = pages
        return OCRResult(
            engine="fixture",
            version="1",
            languages=["nld", "fra"],
            pages=[TextPage(number=page, text=ELECTRICAL) for page in pages],
        )


async def test_mixed_pdf_only_reads_poor_page_and_preserves_numbers(settings: Settings) -> None:
    config = settings.model_copy(update={"max_upload_bytes": 100_000})
    adapter = DoubleOCR()
    native = await read_document(text_pdf(EPC), config, ocr=adapter)
    assert native.ocr is None and not adapter.called
    mixed = await read_document(text_pdf("scan", EPC), config, ocr=adapter)
    assert adapter.called == (1,)
    assert mixed.pages[1].text == native.pages[0].text
    assert [page.number for page in mixed.pages] == [1, 2]
    assert mixed.ocr and mixed.ocr.pages == [1]
    result = extract_fields(mixed, AnalysisKind.ELECTRICAL_INSPECTION)
    assert any(field.page == 1 and field.key.endswith(".address") for field in result)


async def test_ocr_page_budget_is_checked_before_invoking_worker(settings: Settings) -> None:
    config = settings.model_copy(update={"ocr_max_pages": 1, "max_upload_bytes": 100_000})
    adapter = DoubleOCR()
    with pytest.raises(ExtractionFailure, match="ocr_page_limit"):
        await read_document(text_pdf("scan", "scan"), config, ocr=adapter)
    assert not adapter.called


@pytest.mark.parametrize("reason", ["ocr_output_invalid", "ocr_text_unusable", "ocr_timeout"])
async def test_ocr_failures_remain_typed(settings: Settings, reason: str) -> None:
    class BrokenOCR:
        async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult:
            if reason == "ocr_timeout":
                await asyncio.sleep(10)
            return OCRResult(
                engine="fixture",
                version="1",
                languages=["nld"],
                pages=[TextPage(number=2 if reason == "ocr_output_invalid" else 1, text="x")],
            )

    with pytest.raises(ExtractionFailure, match=reason):
        await read_document(
            text_pdf("scan"),
            settings.model_copy(update={"ocr_timeout_seconds": 0.01}),
            ocr=BrokenOCR(),
        )


async def test_local_worker_cannot_exceed_output_budget(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    worker = tmp_path / "oversized-ocr"
    worker.write_text(f"#!{sys.executable}\nimport sys\nsys.stdout.write('x' * 65536)\n")
    worker.chmod(0o700)
    monkeypatch.setattr(ocr_module, "MAX_OUTPUT_BYTES", 4096)
    async with asyncio.timeout(5):
        with pytest.raises(ExtractionFailure, match="ocr_text_limit"):
            await LocalOCR(worker).recognize(b"", (1,))


@pytest.mark.parametrize(
    "keys,association,expected",
    [
        ({"inspection_type"}, AssociationStatus.UNVERIFIED, ExtractionQuality.MINIMAL),
        (
            {"inspection_type", "conforming"},
            AssociationStatus.UNVERIFIED,
            ExtractionQuality.PARTIAL,
        ),
        (
            {"inspection_type", "conforming", "inspection_date", "address"},
            AssociationStatus.MATCHED,
            ExtractionQuality.COMPLETE,
        ),
        (
            {"inspection_type", "conforming", "inspection_date", "address"},
            AssociationStatus.MISMATCH,
            ExtractionQuality.PARTIAL,
        ),
    ],
)
def test_completed_extraction_has_separate_quality(
    keys: set[str], association: AssociationStatus, expected: ExtractionQuality
) -> None:
    quality, _ = assess_quality(
        AnalysisKind.ELECTRICAL_INSPECTION,
        ExtractionStatus.READY,
        {"document.electrical." + key for key in keys},
        association,
    )
    assert quality == expected


def test_electrical_structural_rows_and_explicit_negative_result() -> None:
    pages = page_text(ELECTRICAL)
    assert classify(pages).predicted_kind == AnalysisKind.ELECTRICAL_INSPECTION
    fields = extract_fields(pages, AnalysisKind.ELECTRICAL_INSPECTION)
    values = {field.key.rsplit(".", 1)[-1]: field.value for field in fields}
    assert values == {
        "certificate_id": "TEST-100",
        "inspection_body": "Fictieve Inspectie",
        "inspection_type": "periodieke controle",
        "address": "Teststraat 42, 9000 Gent",
        "inspection_date": "2025-09-08",
        "conforming": False,
        "conclusion": "niet-conform",
    }
    assert (
        assess_quality(
            AnalysisKind.ELECTRICAL_INSPECTION,
            ExtractionStatus.READY,
            {f.key for f in fields},
            AssociationStatus.MATCHED,
        )[0]
        == ExtractionQuality.COMPLETE
    )


def test_french_installation_address_ignores_company_address_and_unknown_result() -> None:
    pages = page_text(
        "Adresse du siège: Bureaux 2, 8000 Brugge\n"
        "Adresse de l’installation:\nTeststraat 42, 9000 Gent\n"
        "Conclusion: voir remarques\n"
    )
    fields = extract_fields(pages, AnalysisKind.ELECTRICAL_INSPECTION)
    assert [(f.key, f.value) for f in fields] == [
        ("document.electrical.address", "Teststraat 42, 9000 Gent")
    ]


def test_ovam_cover_and_metadata_are_bounded_to_the_site() -> None:
    pages = page_text(ASBESTOS)
    assert classify(pages).predicted_kind == AnalysisKind.ASBESTOS_CERTIFICATE
    fields = extract_fields(pages, AnalysisKind.ASBESTOS_CERTIFICATE)
    values = {field.key.rsplit(".", 1)[-1]: field.value for field in fields}
    assert values["address"] == "Teststraat 42, 9000 Gent"
    assert values["issue_date"] == "2025-02-01"
    assert values["certificate_id"] == "TEST-2025"
    assert values["valid_until"] == "2035-02-01"
    assert values["asbestos_safe"] is False
    without_anchor = page_text(ASBESTOS.replace("\nAsbestinventarisattest\n", "\nVoettekst\n"))
    assert not any(
        field.key.endswith(".address")
        for field in extract_fields(without_anchor, AnalysisKind.ASBESTOS_CERTIFICATE)
    )


def test_flood_scores_require_a_confirmed_report_layout_and_explicit_grades() -> None:
    assert classify(page_text(FLOOD)).predicted_kind == AnalysisKind.FLOOD_REPORT
    fields = extract_fields(page_text(FLOOD), AnalysisKind.FLOOD_REPORT)
    values = {f.key: f.value for f in fields}
    assert values["document.flood.p_score"] == "B"
    assert values["document.flood.g_score"] == "C"
    assert values["document.flood.issue_date"] == "2025-09-08"
    assert values["document.flood.address"] == "Teststraat 42, 9000 Gent"
    assert values["document.flood.parcel.capakey"] == "11001B0001/00S000"
    assert values["document.flood.signal_area"] is True
    assert values["document.flood.delineated_zone"] is False
    assert "document.flood.flood_risk_zone" not in values
    no_source = page_text(FLOOD.replace("waterinfo.vlaanderen.be", "example.test"))
    assert classify(no_source).predicted_kind == AnalysisKind.UNKNOWN
    assert not extract_fields(no_source, AnalysisKind.FLOOD_REPORT)
    absent_grade = page_text(FLOOD.replace("P-score B", "P-score niet beschikbaar"))
    assert not any(
        f.key == "document.flood.p_score"
        for f in extract_fields(absent_grade, AnalysisKind.FLOOD_REPORT)
    )


async def test_ready_document_with_old_parser_can_be_read_again(
    analysis_client: AsyncClient, db: AsyncSession
) -> None:
    wid, did = await prepare(analysis_client, ELECTRICAL)
    first = (await analyze(analysis_client, wid, did)).json()
    previous = await db.get(DocumentAnalysis, UUID(first["id"]))
    assert previous is not None
    previous.parser_version = "electrical:1.0.0"
    await db.commit()
    before = (await analysis_client.get(f"/api/v1/workspaces/{wid}/dossier")).json()
    assert before["documents"][0]["can_retry"]
    updated = (await analyze(analysis_client, wid, did)).json()
    assert updated["id"] != first["id"] and updated["parser_version"] == "electrical:2.0.0"
    history = (
        await analysis_client.get(
            f"/api/v1/workspaces/{wid}/documents/{did}/analysis?include_history=true"
        )
    ).json()
    assert history["history"][0]["parser_version"] == "electrical:1.0.0"
    assert (await analyze(analysis_client, wid, did)).json()["id"] == updated["id"]


@pytest.mark.parametrize("mismatch", [False, True])
async def test_documentary_flood_evidence_and_official_fallback(
    analysis_client: AsyncClient, mismatch: bool
) -> None:
    text = FLOOD.replace("11001B0001", "11001B0777") if mismatch else FLOOD
    wid, did = await prepare(analysis_client, text)
    result = (await analyze(analysis_client, wid, did)).json()
    assert result["association"]["status"] == ("MISMATCH" if mismatch else "MATCHED")
    evidence = (await analysis_client.get(f"/api/v1/workspaces/{wid}/evidence")).json()
    scores = [e for e in evidence if e["key"].endswith((".p_score", ".g_score"))]
    assert len(scores) == 2 and all(e["authority"] == "DOCUMENTED" for e in scores)
    assert all(e["source_locator"]["page"] == 1 for e in scores)
    dossier = (await analysis_client.get(f"/api/v1/workspaces/{wid}/dossier")).json()
    assert dossier["property"]["flood"]["status"] == "MANUAL_OFFICIAL_LOOKUP_REQUIRED"
    if mismatch:
        assert any(
            row["code"] == "DOCUMENT_PROPERTY_ASSOCIATION" and row["severity"] == "WARNING"
            for row in dossier["findings"]
        )


async def test_ocr_reanalysis_records_page_provenance_and_deletes_artifact(
    analysis_client: AsyncClient,
    db: AsyncSession,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await attest(analysis_client)
    wid = await workspace(analysis_client)
    await resolve(analysis_client, wid)
    uploaded = await upload(analysis_client, wid, text_pdf("scan"))
    did = uploaded.json()["id"]
    assert (await analyze(analysis_client, wid, did)).json()["status"] == "OCR_REQUIRED"

    actual = ocr_module.read_document
    mock = DoubleOCR()

    async def read(content: bytes, config: Settings) -> PageText:
        return await actual(content, config, ocr=mock)

    monkeypatch.setattr("viesett.services.document_analysis.read_document", read)
    result = (await analyze(analysis_client, wid, did)).json()
    assert result["status"] == "READY" and result["association"]["status"] == "MATCHED"
    assert (await analyze(analysis_client, wid, did)).json()["id"] == result["id"]
    evidence = (await analysis_client.get(f"/api/v1/workspaces/{wid}/evidence")).json()
    derived = [e for e in evidence if e["document_id"] == did]
    assert derived and all(e["source_locator"]["ocr_engine"] == "fixture" for e in derived)
    assert all(e["authority"] == "DOCUMENTED" and e["source_locator"]["page"] == 1 for e in derived)
    artifact = await db.scalar(select(DocumentTextArtifact))
    assert artifact is not None
    original = Path(settings.storage_root) / artifact.storage_key
    assert json.loads(original.read_text())["ocr"]["pages"] == [1]
    assert "Fictieve Inspectie" not in caplog.text
    assert (
        await analysis_client.delete(f"/api/v1/workspaces/{wid}/documents/{did}")
    ).status_code == 204
    assert not original.exists()
    assert (
        await db.scalar(
            select(DocumentAnalysis.id).where(DocumentAnalysis.document_id == UUID(did))
        )
        is None
    )
