"""Fictional page layouts and dossier transitions. No customer files or identifiers."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.helpers import owner
from tests.test_coownership_engine import context
from tests.test_document_jobs import enqueue_pdf
from tests.test_document_jobs import queued_client as queued_client
from tests.test_document_jobs import worker as worker
from tests.test_journey import buyer as buyer
from tests.test_journey import read
from tests.test_journey import sample as sample
from tests.test_m8_buyer_dossier import EPC_COVER, FLOOD, pages
from viesett.assistant.context import snapshot
from viesett.demo_documents import ELECTRICAL, text_pdf
from viesett.document_intelligence.association import associate
from viesett.document_intelligence.epc_scale import read_scale
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_worker import DocumentWorker
from viesett.domain.intelligence import AnalysisKind as Kind
from viesett.domain.intelligence import PageTextState
from viesett.domain.property import OfficialParcel
from viesett.domain.types import EpcLabel
from viesett.services.buyer_presentation import association_note

WRAPPED = (
    "De installatie is niet conform aan de voorschriften van Boek 1 betreffende de\n"
    "elektrische installaties op laagspanning en op zeer lage spanning."
)


@pytest.mark.parametrize(
    ("line", "quote", "result"),
    [
        (WRAPPED, "niet conform", False),
        (WRAPPED.replace("ff", "ﬀ"), "niet conform", False),
        ("Besluit: De installatie is conform met het AREI.", "conform", True),
        (
            "Conclusion: L’installation électrique n’est pas conforme au RGIE.",
            "n’est pas conforme",
            False,
        ),
        ("L'installation est conforme aux prescriptions du RGIE.", "est conforme", True),
        ("L'installation est non-conforme au RGIE.", "est non-conforme", False),
    ],
)
def test_localized_decision_span(line: str, quote: str, result: bool) -> None:
    fields = extract_fields(pages("Cover", "Bijlage", line), Kind.ELECTRICAL_INSPECTION)
    (verdict,) = [f for f in fields if f.key.endswith(".conforming")]
    assert verdict.page == 3 and verdict.value is result
    assert line[verdict.start : verdict.end] == quote


@pytest.mark.parametrize(
    "line",
    [
        "Besluit: [ ] conform [ ] niet conform",
        "Besluit: conform\nniet conform",
        "Conclusion: conforme\nsous réserve du contrôle final",
        "Besluit: n1et conform",
        "Besluit: conform\nConclusie: niet conform",
        "Installatie A\n" + WRAPPED + "\nInstallatie B",
        "Nombre d'installations: 2\nConclusion: conforme",
        "Adres: Proefweg 4, 9000 Gent\n" + WRAPPED + "\nAdres: Proefweg 5, 9000 Gent",
        WRAPPED + "\nbehalve voor de schuur",
        WRAPPED.replace("zeer lage spanning.", "zeer lage spanning, mits herkeuring."),
    ],
)
def test_do_not_collapse_uncertain_or_cross_scope_answers(line: str) -> None:
    fields = extract_fields(pages(line), Kind.ELECTRICAL_INSPECTION)
    assert not any(f.key.endswith((".conforming", ".conclusion")) for f in fields)


def test_failed_ocr_text_is_not_a_verdict() -> None:
    p = pages(WRAPPED)
    p.pages[0].state = PageTextState.FAILED
    assert not extract_fields(p, Kind.ELECTRICAL_INSPECTION)


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        ("EPC-label: B", "B"),
        ("Energielabel\nA+\nA\nB\nC", ""),
        ("Energielabel: A B C D", ""),
        ("", ""),
        ("Label: E\nLabel: D", ""),
    ],
)
def test_native_grade_is_not_selected_from_legend_or_score(tail: str, expected: str) -> None:
    fields = extract_fields(pages(EPC_COVER + tail), Kind.EPC)
    assert [f.value for f in fields if f.key.endswith(".label")] == ([expected] if expected else [])
    assert [f.value for f in fields if f.key.endswith(".energy_score")] == [482]


@pytest.mark.parametrize(
    "mode",
    ["clear", "two", "faint", "disagree", "small", "edge", "no-pointer", "wrong", "no-anchor"],
)
def test_selected_cell_needs_one_pointer_and_two_matching_readings(mode: str) -> None:
    def row(y: int) -> bytes:
        stripe = bytearray([255]) * 1600
        if y >= 1248:
            for i in range(7):
                start = round((106 + 112 * i) * 1.6)
                stripe[start : start + 173] = bytes([142]) * 173
        elif y >= 1224 and mode != "no-pointer":
            radius = 13 - (y - 1224) // 2
            for x in [614, 794] if mode == "two" else [530 if mode == "edge" else 614]:
                stripe[x - radius : x + radius] = bytes(2 * radius)
        return bytes(stripe)

    def glyph(box: tuple[int, int, int, int], threshold: int) -> tuple[str, int]:
        assert box[0] < 614 < box[2] and box[1] > 1248
        if mode == "wrong" or (mode == "disagree" and threshold == 248):
            return "E", 98
        return "D", 78 if mode == "faint" else 93

    grade = read_scale(
        EPC_COVER if mode != "no-anchor" else "Energielabel",
        [1200],
        (800, 1125) if mode == "small" else (1600, 2250),
        row,
        glyph,
    )
    assert grade == ("D" if mode == "clear" else None)


def test_graphical_grade_evidence_and_native_conflict() -> None:
    packet = pages(EPC_COVER + "\nC")
    front = packet.pages[0]
    front.scale_label = EpcLabel.C
    assert not any(f.key.endswith(".label") for f in extract_fields(packet, Kind.EPC))
    front.state = PageTextState.OCR_TEXT
    fields = extract_fields(packet, Kind.EPC)
    (grade,) = [f for f in fields if f.key.endswith(".label")]
    assert grade.value == "C" and grade.page == 1 and front.text[grade.start : grade.end] == "C"
    assert grade.section and "marker" in grade.section
    front.text = "EPC-label: E\n" + front.text
    fields = extract_fields(packet, Kind.EPC)
    assert not any(f.key.endswith(".label") for f in fields)
    assert any(f.key.endswith(".conflict") and f.value == "label" for f in fields)


@pytest.mark.parametrize(
    ("extra", "other", "stale", "status", "signal"),
    [
        ("", "11002B0009/00S000", False, "UNVERIFIED", "section_number_only"),
        ("", "11002B0001/00S000", False, "UNVERIFIED", "ambiguous_cadastral_reference"),
        (
            "Kadastraal afdelingsnummer: 11003",
            "11002B0009/00S000",
            False,
            "MISMATCH",
            "different_capakey",
        ),
        (
            "Kadastraal afdelingsnummer: 11001",
            "11002B0009/00S000",
            False,
            "MATCHED",
            "partial_parcel_coverage",
        ),
        ("CaPaKey: 11001B0001/00S000", "11002B0009/00S000", False, "MATCHED", "exact_capakey"),
        ("CaPaKey: 11001B0001/00S000", "11002B0009/00S000", True, "UNVERIFIED", ""),
        ("", "11002B0009/00S000", False, "MISMATCH", "different_section_number"),
    ],
)
def test_separate_parcel_and_building_scope(
    extra: str, other: str, stale: bool, status: str, signal: str
) -> None:
    anchor = context().property
    anchor.stale = stale
    anchor.parcels = [
        OfficialParcel(
            official_id=key,
            capakey=key,
            address_official_ids=["1"],
            status="gerealiseerd",
            source_uri="https://example.test/parcel",
            retrieved_at=datetime(2026, 1, 1, tzinfo=UTC),
        )
        for key in ["11001B0001/00S000", other]
    ]
    text = FLOOD.replace("0001/", "0008/") if signal == "different_section_number" else FLOOD
    result = associate(extract_fields(pages(text + extra), Kind.FLOOD_REPORT), anchor)
    assert result.status == status
    assert signal in result.signals if signal else not result.signals
    if signal == "section_number_only":
        assert "division code is unconfirmed" in association_note("FLOOD_REPORT", result)
    assert not anchor.flood.p_score and not anchor.flood.g_score


async def test_question_and_journey_follow_current_sources(
    buyer: AsyncClient, sample: tuple[str, dict[str, Any]], db: AsyncSession
) -> None:
    path, d = sample
    old = next(doc["id"] for doc in d["documents"] if doc["kind"] == "ELECTRICAL_INSPECTION")
    assert (await buyer.delete(f"{path}/documents/{old}")).status_code == 204

    async def put(text: str) -> str:
        response = await buyer.post(
            path + "/document-intake",
            headers={"content-type": "application/pdf"},
            content=text_pdf(text),
        )
        assert response.status_code == 200
        return str(response.json()["documents"][0]["id"])

    async def check(count: int) -> None:
        data = (await buyer.get(path + "/dossier")).json()
        questions = [q for q in data["questions"] if q["key"] == "electrical-conclusion"]
        actions = [
            a
            for a in (await read(buyer, path))["actions"]
            if a["question_key"] == "electrical-conclusion"
        ]
        assert len(questions) == len(actions) == count
        if count:
            assert questions[0]["question_text_nl"] and actions[0]["request_nl"]
            assert all(s["page"] is None for s in questions[0]["sources"])

    partial = await put(ELECTRICAL.replace("Besluit: niet-conform", "Besluit: onduidelijk"))
    await check(1)
    await check(1)
    view = await snapshot(db, await owner(buyer), UUID(path.split("/")[-1]))
    assert not any(o.field == "electrical.conforming" for o in view.observations)
    await db.commit()
    valid = await put(ELECTRICAL.replace("Besluit: niet-conform", WRAPPED))
    await check(0)
    assert (await buyer.delete(f"{path}/documents/{valid}")).status_code == 204
    await check(1)
    assert (await buyer.delete(f"{path}/documents/{partial}")).status_code == 204
    await check(0)


async def test_worker_publishes_only_cited_native_conclusion(
    queued_client: AsyncClient, worker: DocumentWorker
) -> None:
    wid, did = await enqueue_pdf(queued_client, text_pdf(ELECTRICAL.split("Besluit:")[0], WRAPPED))
    assert await worker.run_once()
    rows = (await queued_client.get(f"/api/v1/workspaces/{wid}/evidence")).json()
    (verdict,) = [e for e in rows if e["document_id"] == did and e["key"].endswith(".conforming")]
    assert verdict["source_locator"]["page"] == 2
    assert verdict["source_locator"]["extraction_method"] == "NATIVE_TEXT"
    assert verdict["authority"] == "DOCUMENTED"
