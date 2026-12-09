"""M8 regressions for document authority and buyer-facing decisions."""

from dataclasses import replace
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.document_fixtures import ASBESTOS, ELECTRICAL, text_pdf
from tests.helpers import upload
from tests.test_document_analysis import analyze, prepare
from tests.test_due_diligence_rules import context, doc
from viesett.db.models import EvidenceItem
from viesett.document_intelligence.association import associate, flood_parcel_references
from viesett.document_intelligence.extractors import extract_fields
from viesett.domain.intelligence import AnalysisKind, AssociationStatus, PageText, TextPage
from viesett.domain.property import FloodResult, OfficialAddress, OfficialParcel, PropertySnapshot
from viesett.domain.types import Authority, SourceType
from viesett.rules.engine import evaluate

EPC_COVER = """Energieprestatiecertificaat
Residentiële eenheid
Teststraat 42, 9000 Gent
Woning, halfopen bebouwing
Certificaatnummer: SYNTHETIC-EPC-LAYOUT
Energielabel
482 kWh / (m2 jaar)
Gemiddelde energiescore
241 kWh / (m2 jaar)
Doelstelling 2050
100 kWh / (m2 jaar)
Datum: 12-01-2026
Dit certificaat is geldig tot 12 januari 2036.
"""
FLOOD = """Overstromingsrapport 10/01/2026
Identificatie perceel en gebouwen
Waterinfo.vlaanderen.be
Perceelscore (P-score): A
Gebouwenscore (G-score): B
Afdeling 2 Sectie B Perceelnummer 0001/00S000
"""


def pages(*text: str) -> PageText:
    return PageText(
        parser_version="synthetic",
        pages=[TextPage(number=i, text=p) for i, p in enumerate(text, 1)],
    )


def test_residential_cover_reads_score_without_inventing_a_letter() -> None:
    result = extract_fields(pages(EPC_COVER), AnalysisKind.EPC)
    extracted = {f.key.rsplit(".", 1)[-1]: f for f in result}
    assert extracted["energy_score"].value == 482
    assert extracted["energy_score"].page == 1
    assert extracted["energy_score_unit"].value == "kWh/(m² year)"
    assert extracted["address"].value == "Teststraat 42, 9000 Gent"
    assert extracted["issue_date"].value == "2026-01-12"
    assert extracted["valid_until"].value == "2036-01-12"
    assert extracted["property_type"].value == "woning"
    assert extracted["residential"].value is True
    assert extracted["certificate_id"].value == "SYNTHETIC-EPC-LAYOUT"
    assert "label" not in extracted


def test_conflicting_current_scores_are_withheld_but_explicit_grade_is_read() -> None:
    values = extract_fields(
        pages(EPC_COVER + "EPC-label: C\n", "Uw huidige energiescore: 395 kWh/(m² jaar)"),
        AnalysisKind.EPC,
    )
    assert {f.value for f in values if f.key == "document.epc.label"} == {"C"}
    assert all(f.key != "document.epc.energy_score" for f in values)


@pytest.mark.parametrize(
    "additional,expected,ambiguous",
    [
        ("", set(), False),
        ("Kadastraal afdelingsnummer: 11001\n", {"11001B0001/00S000"}, False),
        ("Kadastraal afdelingsnummer: 11001\nKadastraal afdelingsnummer: 11002\n", set(), True),
        ("Afdeling 3 Sectie B Perceelnummer 0002/00D000\n", set(), True),
    ],
)
def test_waterinfo_short_parcel_requires_independent_division(
    additional: str, expected: set[str], ambiguous: bool
) -> None:
    fields = extract_fields(pages(FLOOD + additional), AnalysisKind.FLOOD_REPORT)
    assert flood_parcel_references(fields) == (expected, ambiguous)


@pytest.mark.parametrize(
    "extra,status",
    [
        ("", "UNVERIFIED"),
        ("CaPaKey: 11001B0001/00S000", "MATCHED"),
        ("Kadastraal afdelingsnummer: 11001", "MATCHED"),
        ("Kadastraal afdelingsnummer: 11002", "MISMATCH"),
        ("CaPaKey: 11001B0009/00G004\nKadastraal afdelingsnummer: 11001", "MISMATCH"),
        ("CaPaKey: 11001B0001/00S000\nCaPaKey: 11001B0009/00G004", "POSSIBLE_MATCH"),
    ],
)
def test_flood_association_compares_full_keys_across_multiple_parcels(
    extra: str, status: str
) -> None:
    retrieved = datetime(2026, 12, 8, tzinfo=UTC)
    address = OfficialAddress(
        canonical_address="Teststraat 42, 9000 Gent",
        official_id="1",
        street_name="Teststraat",
        house_number="42",
        postal_code="9000",
        municipality="Gent",
        status="inGebruik",
        source_uri="https://example.test/addresses/1",
        retrieved_at=retrieved,
    )
    official = PropertySnapshot(
        workspace_id=uuid4(),
        resolution_status="RESOLVED",
        latest_input_address_query=None,
        snapshot_input_address_query=None,
        property_key="fixture",
        identity_revision="current",
        last_successful_retrieval=retrieved,
        stale=False,
        address=address,
        parcels=[
            OfficialParcel(
                official_id=key,
                capakey=key,
                address_official_ids=["1"],
                status="gerealiseerd",
                source_uri="https://example.test/parcels",
                retrieved_at=retrieved,
            )
            for key in ["11001B0001/00S000", "11001B0009/00G004"]
        ],
        flood=FloodResult(status="MANUAL_OFFICIAL_LOOKUP_REQUIRED"),
    )
    fields = extract_fields(pages(FLOOD + extra + "\n"), AnalysisKind.FLOOD_REPORT)
    result = associate(fields, official)
    assert result.status == status
    if status == "MATCHED":
        assert result.matched_parcels == ["11001B0001/00S000"]
    assert official.flood.p_score is None and official.flood.g_score is None


@pytest.mark.parametrize("status", ["MATCHED", "MISMATCH", "POSSIBLE_MATCH", "UNVERIFIED"])
def test_asbestos_observations_require_confirmed_property(status: str) -> None:
    source = doc(AnalysisKind.ASBESTOS_CERTIFICATE, asbestos_safe=False)
    result = evaluate(context(replace(source, association=AssociationStatus(status))))
    issues = [f for f in result.findings if f.code == "FL_ASBESTOS_ADVERSE_OBSERVATION"]
    if status != "MATCHED":
        assert not issues
        return
    (finding,) = issues
    assert finding.observation and finding.observation.authority == "DOCUMENTED"
    assert finding.observation.currentness == "VALIDITY_UNVERIFIED"
    assert finding.evidence_ids == source.fields["asbestos_safe"][0].evidence_ids
    assert (
        next(r for r in result.requirements if r.rule.code == "FL_ASBESTOS_REQUIRED").applicability
        == "CONDITIONAL"
    )


def test_asbestos_conflict_and_historical_observation() -> None:
    negative = doc(AnalysisKind.ASBESTOS_CERTIFICATE, asbestos_safe=False, variant="PRIVATE_UNIT")
    positive = doc(AnalysisKind.ASBESTOS_CERTIFICATE, asbestos_safe=True, variant="PRIVATE_UNIT")
    findings = evaluate(context(negative, positive)).findings
    (conflict,) = [f for f in findings if f.code == "FL_ASBESTOS_CONCLUSION_CONFLICT"]
    assert conflict.conflicting_sources and set(conflict.document_ids) == {negative.id, positive.id}
    assert not any(f.code == "FL_ASBESTOS_ADVERSE_OBSERVATION" for f in findings)
    expired = doc(AnalysisKind.ASBESTOS_CERTIFICATE, asbestos_safe=False, valid_until="2025-01-01")
    (historical,) = [
        f
        for f in evaluate(context(expired, positive)).findings
        if f.code == "FL_ASBESTOS_ADVERSE_OBSERVATION"
    ]
    assert historical.observation and historical.observation.currentness == "HISTORICAL"


async def test_real_pipeline_outputs_buyer_findings_questions_and_choice(
    analysis_client: AsyncClient, db: AsyncSession
) -> None:
    client = analysis_client
    wid, asbestos_id = await prepare(client, ASBESTOS)
    route = f"/api/v1/workspaces/{wid}"
    assert (await analyze(client, wid, asbestos_id)).status_code == 200
    for draft in (ELECTRICAL, EPC_COVER, FLOOD):
        added = await upload(client, wid, text_pdf(draft))
        assert added.status_code == 201
        assert (await analyze(client, wid, added.json()["id"])).status_code == 200
    state = (await client.get(route + "/dossier")).json()
    (issue,) = [f for f in state["findings"] if f["code"] == "FL_ASBESTOS_ADVERSE_OBSERVATION"]
    assert issue["category"] == "DOCUMENTED_ISSUE"
    assert {(s["label"], s["page"]) for s in issue["sources"] if s["document_id"]} == {
        ("Asbestos certificate", 1)
    }
    assert state["completeness"]["percentage"] is None
    assert not state["property"]["flood"]["p_score"]
    by_key = {q["key"]: q for q in state["questions"]}
    assert by_key["asbestos-measures"]["finding_ids"] == [issue["id"]]
    assert by_key["asbestos-measures"]["question_text_nl"]
    assert by_key["soil-transfer"]["target_role"] == "NOTARY"
    assert by_key["flood-identity"]["target_role"] == "AGENT"
    assert sum(q["key"] == "soil-certificate" for q in state["questions"]) == 1
    (epc_question,) = [q for q in state["questions"] if q["key"].startswith("epc-copy:")]
    assert "the energy label" in epc_question["question_text"]
    assert "property address" not in epc_question["question_text"]
    assert "energy score" not in epc_question["question_text"]
    (option,) = state["context_questions"]
    assert set(option["affected_rule_codes"]) == {"FL_EPC_REQUIRED", "FL_SOIL_REQUIRED"}
    answer_route = route + "/context/PURCHASE_INTENT"
    assert (await client.post(answer_route, json={"value": "SIGNED"})).status_code == 422
    declined = (await client.post(answer_route, json={"value": "NOT_SURE"})).json()
    assert (
        not declined["context_questions"] and declined["context_answers"][0]["value"] == "NOT_SURE"
    )
    assert {q["key"]: (q["question_text"], q["sources"]) for q in declined["questions"]} == {
        q["key"]: (q["question_text"], q["sources"]) for q in state["questions"]
    }
    assert {i for q in declined["questions"] for i in q["finding_ids"]} <= {
        f["id"] for f in declined["findings"]
    }
    planned = (await client.post(answer_route, json={"value": "PURCHASE"})).json()
    assert planned["context_answers"][0]["authority"] == "UNVERIFIED"
    assert {
        r["rule"]["code"]
        for r in planned["requirements"]
        if r["applicability_basis"] == "BUYER_CONTEXT"
    } == {"FL_EPC_REQUIRED", "FL_SOIL_REQUIRED"}
    assert planned["completeness"] == state["completeness"]
    assert (await client.get(route + "/dossier")).json()["questions"] == planned["questions"]
    db.add(
        EvidenceItem(
            workspace_id=UUID(wid),
            document_id=UUID(asbestos_id),
            key="transaction.qualifying_transfer",
            typed_value={"kind": "boolean", "value": False},
            authority=Authority.DOCUMENTED,
            source_type=SourceType.DOCUMENT,
            source_locator={"page": 1},
        )
    )
    await db.commit()
    contradicted = (await client.get(route + "/dossier")).json()
    assert contradicted["context_answers"][0]["review_needed"]
    assert not any(
        r["applicability_basis"] == "BUYER_CONTEXT" for r in contradicted["requirements"]
    )
    assert not (await client.delete(answer_route)).json()["context_answers"]
