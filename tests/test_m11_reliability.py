"""M11 labelled regression set, safety controls and publication fences. No external calls."""

import asyncio
import hashlib
import json
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.coownership_fixtures import AGM_FR, DEED_NL, IDENTITY_FR, IDENTITY_NL, SYNDIC_NL
from tests.helpers import owner, upload
from tests.m11_corpus import FR, WATER, build, fact
from tests.test_coownership_api import add, co, setup
from tests.test_coownership_engine import context
from tests.test_corpus_evaluation import entry, manifest
from tests.test_document_analysis import analyze
from tests.test_document_jobs import enqueue_pdf
from tests.test_document_jobs import queued_client as queued_client
from tests.test_document_jobs import worker as worker
from tests.test_journey import buyer as buyer
from tests.test_journey import read
from tests.test_journey import sample as sample
from tests.test_m7_documents import DoubleOCR
from tests.test_m91_documents import OTHER, REQUEST, pages
from viesett.assistant.context import snapshot
from viesett.coownership.extraction import amount, extract_co
from viesett.demo_documents import ASBESTOS, ELECTRICAL, EPC, SOIL, text_pdf
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.classification import classify, effective_kind
from viesett.document_intelligence.extractors import extract_fields, parse_date
from viesett.document_intelligence.ocr import OCRResult
from viesett.document_intelligence.quality import field_coverage
from viesett.document_worker import DocumentWorker
from viesett.domain.intelligence import AnalysisKind as Kind
from viesett.domain.intelligence import AssociationStatus, ExtractionStatus
from viesett.rules.engine import DocumentInput, Fact, RuleContext, evaluate
from viesett.tools.evaluate_corpus import CorpusEntry, evaluate_corpus, score_fields


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("1 maart 2024", "2024-03-01"),
        ("29 février 2024", "2024-02-29"),
        ("2 août 2025", "2025-08-02"),
        ("2025-01-03", "2025-01-03"),
        ("31 juni 2026", None),
        ("1 1/02/2026", None),
        ("5 fXvrier 2026", None),
    ],
)
def test_calendar_dates(printed: str, expected: str | None) -> None:
    assert parse_date(printed) == expected


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("€ -1 204,00", ("-1204.00", "EUR")),
        ("0,00 EUR", ("0.00", "EUR")),
        ("2.000,25 USD", ("2000.25", "USD")),
        ("EUR 5 GBP", None),
        ("1.000 EUR", None),
        ("1 20,00 EUR", None),
        ("0", None),
    ],
)
def test_exact_amounts(printed: str, expected: tuple[str, str] | None) -> None:
    assert amount(printed) == expected


@pytest.mark.parametrize(
    "heading",
    [
        "Energieprestatie-\ncertificaat",
        "Energieprestatiecerti\u00adficaat",
        "Energieprestatiecertiﬁcaat",
    ],
)
def test_wrapped_title_score_and_original_offsets(heading: str) -> None:
    content = (
        EPC.replace("Energieprestatiecertificaat", heading)
        .replace("450", "1.120,50")
        .replace("EPC-label", "Energie-\nlabel")
    )
    p = pages("Voorblad", content, content)
    assert classify(p).predicted_kind == Kind.EPC
    result = {f.key: f for f in extract_fields(p, Kind.EPC)}
    score = result["document.epc.energy_score"]
    assert (
        score.value == 1120.5 and content[score.start : score.end] == "1.120,50" and score.page == 2
    )
    assert result["document.epc.label"].value == "E"


@pytest.mark.parametrize(
    "text,manual",
    [
        ("Te koop met energieprestatiecertificaat\nVEKA\nEPC-label: B", Kind.EPC),
        ("Uitnodiging gewone algemene vergadering\n" + IDENTITY_NL, Kind.AGM_MINUTES),
        (EPC + SOIL, Kind.SOIL_CERTIFICATE),
        (REQUEST + "\nBodemattest\nOVAM", Kind.SOIL_CERTIFICATE),
        ("Kapitaaloproep\nPeriodieke afrekening\n" + IDENTITY_NL, Kind.CAPITAL_CALL),
    ],
)
def test_conflicting_manual_selection(text: str, manual: Kind) -> None:
    prediction = classify(pages(text))
    assert prediction.predicted_kind == effective_kind(prediction, manual) == Kind.UNKNOWN


def test_missing_reference_does_not_consume_a_heading_or_placeholder() -> None:
    for suffix in ("\nEnergielabel", "ONBEKEND", "N/A", "NIET-BESCHIKBAAR"):
        p = pages("Certificaatnummer: " + suffix)
        assert not any(f.key.endswith(".certificate_id") for f in extract_fields(p, Kind.EPC))


def test_explicit_correction_does_not_convert_a_certificate() -> None:
    assert effective_kind(classify(pages(EPC)), Kind.SOIL_CERTIFICATE) == Kind.EPC
    assert effective_kind(classify(pages(EPC)), Kind.UNKNOWN) == Kind.UNKNOWN


def test_separate_printed_box_only_resolves_the_same_unit() -> None:
    anchor = context().property
    assert anchor.address
    anchor.address.box_number = "2"
    assert associate(extract_fields(pages(EPC), Kind.EPC), anchor).status == "POSSIBLE_MATCH"
    for extra, status in [
        ("Bus: 2", "MATCHED"),
        ("Bus: 3", "MISMATCH"),
        ("Bus: 2\nBus: 4", "MISMATCH"),
    ]:
        fields = extract_fields(pages(EPC + extra), Kind.EPC)
        assert associate(fields, anchor).status == status
    anchor.stale = True
    assert associate(extract_fields(pages(EPC + "Bus: 2"), Kind.EPC), anchor).status == "UNVERIFIED"


@pytest.mark.parametrize("extra", ["CaPaKey: " + OTHER, "Gebouw 1\nGebouw 2"])
def test_waterinfo_unallocated_grade_is_not_a_building_result(extra: str) -> None:
    fields = extract_fields(pages(WATER + extra), Kind.FLOOD_REPORT)
    assert not any(f.key.endswith(".g_score") for f in fields)


def test_qualified_or_uncertain_conclusion_does_not_prove_compliance() -> None:
    for phrase in ("conforme sauf les annexes", "n0n conforme", "voir note", "non conform?"):
        p = pages(FR.replace("non conforme", phrase))
        fields = extract_fields(p, Kind.ELECTRICAL_INSPECTION)
        assert not any(f.key.endswith("conforming") for f in fields)
        coverage = field_coverage(p, Kind.ELECTRICAL_INSPECTION, {f.key for f in fields})
        assert coverage and coverage["document.electrical.conforming"] == "UNRELIABLE"
    p = pages(ASBESTOS + "Aanbeveling: Controle\nVerplichte actie: Verwijderen")
    fields = extract_fields(p, Kind.ASBESTOS_CERTIFICATE)
    assert [f.value for f in fields if f.key.endswith("recommendation")] == ["Controle"]
    assert any(f.value == "Verwijderen" and f.key.endswith(".action") for f in fields)


def test_ordinary_minutes_wrapped_and_decomposed_french_heading() -> None:
    text = unicodedata.normalize("NFD", AGM_FR.replace("générale ordinaire", "générale\nordinaire"))
    assert classify(pages(text)).predicted_kind == Kind.AGM_MINUTES


def test_repeated_headers_reversed_columns_and_orphan_rows() -> None:
    p = pages(
        "Renseignements article 3.94\n"
        + IDENTITY_FR
        + "Fonds | Lot | Immeuble\nFonds de roulement | EUR 0,00 | EUR 2.350,60",
        "Fonds | Immeuble | Lot\nFonds de réserve | EUR 6.500,00 | -\nFonds de réserve | EUR 70,00",
        "Fonds de réserve | EUR 1,00 | EUR 55,00",
    )
    fields, meta = extract_co(p, Kind.SYNDIC_INFORMATION)
    assert meta.parse_status == "PARTIALLY_PARSED"
    assert {
        (f.context, f.value, f.page, f.effective_date) for f in fields if f.key.endswith("capital")
    } == {
        ("BUILDING", "2350.60", 1, date(2026, 11, 12)),
        ("LOT", "0.00", 1, date(2026, 11, 12)),
        ("BUILDING", "6500.00", 2, date(2026, 11, 12)),
    }


def test_incomplete_reading_never_closes_a_requirement() -> None:
    fields: dict[str, tuple[Fact, ...]] = {
        f.key.split(".", 2)[2]: (Fact(f.value, ()),) for f in extract_fields(pages(EPC), Kind.EPC)
    }
    doc = DocumentInput(
        UUID(int=1),
        Kind.EPC,
        ExtractionStatus.READY,
        AssociationStatus.MATCHED,
        fields,
        incomplete_reading=True,
    )
    result = evaluate(RuleContext(date(2026, 11, 12), (doc,)))
    assert next(r for r in result.requirements if r.kind == Kind.EPC).presence == "UNUSABLE"


async def test_corpus_presence_includes_unreadable_pages(tmp_path: Path) -> None:
    (tmp_path / "input.pdf").write_bytes(text_pdf(EPC, "scan"))
    anchor = context().property
    (tmp_path / "anchor.json").write_text(anchor.model_dump_json())
    manifest(tmp_path, [entry("opaque", "input.pdf")])
    path = tmp_path / "manifest.json"
    data = json.loads(path.read_bytes())
    data["property_snapshot"] = "anchor.json"
    path.write_text(json.dumps(data))
    rows = (await evaluate_corpus(tmp_path))["document_coverage"]
    assert isinstance(rows, list) and isinstance(rows[0], dict)
    assert rows[0]["association"] == "MATCHED" and rows[0]["unreadable_pages"] == 1
    presence = rows[0]["presence"]
    assert isinstance(presence, dict) and presence["FL_EPC_REQUIRED"] == "UNUSABLE"


async def test_incomplete_syndic_packet_cannot_confirm_zero_arrears(
    analysis_client: AsyncClient,
) -> None:
    wid = await setup(analysis_client)
    response = await upload(analysis_client, wid, text_pdf(SYNDIC_NL, "scan"))
    assert response.status_code == 201
    result = (await analyze(analysis_client, wid, response.json()["id"])).json()
    assert result["status"] == "READY" and result["page_count"] == 2
    assert any(f["key"] == "document.co.seller_arrears" for f in result["fields"])
    snapshot = await co(analysis_client, wid)
    assert snapshot["co_ownership_status"] == "REVIEW"
    assert snapshot["current_working_capital"] is None
    assert snapshot["seller_arrears"] == []
    assert snapshot["associations"][0]["status"] == "UNVERIFIED"
    await add(analysis_client, wid, DEED_NL)
    snapshot = await co(analysis_client, wid)
    states = {c["code"]: c["status"] for c in snapshot["article_3_94_completeness"]}
    assert states["SELLER_ARREARS"] not in {"PRESENT", "EXPLICIT_NONE"}
    await add(analysis_client, wid, SYNDIC_NL)
    snapshot = await co(analysis_client, wid)
    states = {c["code"]: c["status"] for c in snapshot["article_3_94_completeness"]}
    assert states["SELLER_ARREARS"] == "EXPLICIT_NONE"


async def test_real_and_public_pins_are_independent(tmp_path: Path) -> None:
    pdf = text_pdf(EPC)
    (tmp_path / "example.pdf").write_bytes(pdf)
    manifest(tmp_path, [entry("opaque", "example.pdf")])
    path = tmp_path / "manifest.json"
    data = json.loads(path.read_bytes())
    data.update(material="PUBLIC_TEMPLATE", split="HOLDOUT")
    data["documents"][0]["sha256"] = hashlib.sha256(pdf).hexdigest()
    path.write_text(json.dumps(data))
    pin = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="reuse"):
        await evaluate_corpus(tmp_path, authorized=True, manifest_sha256=pin)
    with pytest.raises(ValueError, match="pin"):
        await evaluate_corpus(tmp_path, public_reuse_reviewed=True)
    assert (await evaluate_corpus(tmp_path, public_reuse_reviewed=True, manifest_sha256=pin))[
        "real_corpus_evaluation"
    ] == "NOT_PERFORMED"
    (tmp_path / "example.pdf").write_bytes(text_pdf(SOIL))
    with pytest.raises(ValueError, match="pin"):
        await evaluate_corpus(tmp_path, public_reuse_reviewed=True, manifest_sha256=pin)


def test_incorrect_span_is_distinct_from_correct_value() -> None:
    data = entry("epc", "input.pdf")
    data["expected_observations"] = [fact("epc.label", "E", "not the source")]
    scores = score_fields(
        CorpusEntry.model_validate(data), extract_fields(pages(EPC), Kind.EPC), pages(EPC)
    )
    assert scores["exact"] == scores["page_matches"] == 1 and not scores["located"]


async def test_all_native_regression_checks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tests.m11_corpus.PROJECT_ROOT", tmp_path)
    root = build("REGRESSION", scans=False)
    report = await evaluate_corpus(root)
    rows = report["document_coverage"]
    assert isinstance(rows, list) and len(rows) == report["evaluated_documents"] == 49
    for row in rows:
        assert (
            isinstance(row, dict) and row["predicted_kind"] == row["kind"] == row["expected_family"]
        )
        scores = row["scores"]
        assert isinstance(scores, dict)
        assert scores["expected"] == scores["located"] == scores["returned"]
        assert scores["association_correct"] and scores["incorrect_completion"] == 0
        assert scores["missed_completion"] == scores["finding_errors"] == scores["forbidden"] == 0


async def test_pending_generation_is_hidden_across_consumers(
    queued_client: AsyncClient, worker: DocumentWorker, db: AsyncSession
) -> None:
    c = queued_client
    wid, did = await enqueue_pdf(c)
    base = "/api/v1/workspaces/" + wid
    path = base + "/documents/" + did + "/analyze"
    assert await worker.run_once()
    initial = (await c.get(base + "/evidence")).json()
    cited = [i for i in initial if i["document_id"] == did]
    assert cited and all(
        i["authority"] == "DOCUMENTED"
        and i["source_locator"]["extraction_method"] == "NATIVE_TEXT"
        and i["source_locator"]["analysis_generation"] == 1
        for i in cited
    )
    uid = await owner(c)
    assert (await c.post(path, json={"manual_kind": "UNKNOWN"})).status_code == 202
    assert (await c.get(base + "/documents/" + did + "/analysis")).status_code == 409
    assert not any(i["document_id"] == did for i in (await c.get(base + "/evidence")).json())
    pending = await snapshot(db, uid, UUID(wid))
    assert not any(o.source.document_id == UUID(did) for o in pending.observations)
    assert not pending.data.documents[0].summary and pending.data.documents[0].analysis_id is None
    assert not any(r.kind == "EPC" and r.presence == "PRESENT" for r in pending.data.requirements)
    assert not any(f.code == "FL_EPC_RENOVATION" for f in pending.data.findings)
    await db.commit()
    assert await worker.run_once()
    assert (await c.post(path, json={"manual_kind": "EPC"})).status_code == 202
    assert await worker.run_once()
    restored = (await c.get(base + "/evidence")).json()
    assert {
        i["source_locator"]["analysis_generation"] for i in restored if i["document_id"] == did
    } == {3}


@pytest.mark.parametrize("mode", ["partial", "neighbor", "full", "request", "fr", "qualified"])
async def test_document_to_buyer_workflow(
    mode: str, buyer: AsyncClient, sample: tuple[str, dict[str, Any]], db: AsyncSession
) -> None:
    path, _ = sample
    content = {
        "partial": SOIL + "Dit bodemattest heeft betrekking op een deel van het perceel.",
        "neighbor": SOIL.replace("CaPaKey: " + OTHER, "Aangrenzend perceel: " + OTHER),
        "full": SOIL,
        "request": REQUEST,
        "fr": FR,
        "qualified": ELECTRICAL.replace(
            "Besluit: niet-conform", "De installatie is conform met het AREI, behalve de badkamer."
        ),
    }[mode]
    response = await buyer.post(
        path + "/document-intake",
        headers={"content-type": "application/pdf"},
        content=text_pdf(content),
    )
    assert response.status_code == 200
    did = UUID(response.json()["documents"][0]["id"])
    view = await snapshot(db, await owner(buyer), UUID(path.split("/")[-1]))
    local = {o.field for o in view.observations if o.source.document_id == did}
    await db.commit()
    board = await read(buyer, path)
    count = sum(a["origin"] == "FL_SOIL_REQUIRED" for a in board["actions"])
    assert count == int(mode != "full")
    if mode == "partial":
        assert "soil.scope" in local
    if mode == "request":
        assert "information.report_type" in local and not any(k.startswith("soil.") for k in local)
    if mode in {"fr", "qualified"}:
        assert ("electrical.conforming" in local) == (mode == "fr")
    if mode == "full":
        assert "soil.gir_recorded" in local
        assert (await buyer.delete(path + "/documents/" + str(did))).status_code == 204
        assert (
            sum(a["origin"] == "FL_SOIL_REQUIRED" for a in (await read(buyer, path))["actions"])
            == 1
        )


async def test_worker_marks_only_actual_ocr_attempts_and_cites_original_page(
    queued_client: AsyncClient, worker: DocumentWorker, monkeypatch: pytest.MonkeyPatch
) -> None:
    entered, finish = asyncio.Event(), asyncio.Event()

    class Paused(DoubleOCR):
        async def recognize(self, content: bytes, pages: tuple[int, ...]) -> OCRResult:
            entered.set()
            await finish.wait()
            return await super().recognize(content, pages)

    engine = Paused()
    monkeypatch.setattr("viesett.document_intelligence.ocr.configured_ocr", lambda config: engine)
    wid, did = await enqueue_pdf(
        queued_client,
        text_pdf(
            "Bijlage met algemene informatie en instructies voor de aanvrager van het verslag.",
            "scan",
        ),
    )
    base = "/api/v1/workspaces/" + wid
    task = asyncio.create_task(worker.run_once())
    try:
        await asyncio.wait_for(entered.wait(), timeout=10)
        document = (await queued_client.get(base + "/dossier")).json()["documents"][0]
        assert document["status"] == "OCR_READING" and document["analysis_id"] is None
        assert (
            await queued_client.post(base + "/documents/" + did + "/analyze", json={})
        ).status_code == 202
    finally:
        finish.set()
        await task
    assert engine.called == (2,)
    rows = [
        r["source_locator"]
        for r in (await queued_client.get(base + "/evidence")).json()
        if r["document_id"] == did
    ]
    assert rows and all(
        r["page"] == 2
        and r["extraction_method"] == "OCR_TEXT"
        and r["ocr_engine"] == "fixture"
        and r["start_offset"] < r["end_offset"]
        and r["analysis_generation"] == 1
        for r in rows
    )
