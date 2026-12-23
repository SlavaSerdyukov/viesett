"""Fictional labelled layouts. No text or values copied from a buyer's documents."""

import json
from pathlib import Path

import pytest

from tests.test_corpus_evaluation import entry, manifest
from viesett.coownership.extraction import extract_co
from viesett.demo_documents import SYNDIC_NL, text_pdf
from viesett.document_intelligence.classification import classify, effective_kind
from viesett.document_intelligence.extractors import extract_fields
from viesett.document_intelligence.quality import assess_quality, field_coverage
from viesett.domain.intelligence import (
    AnalysisKind,
    AssociationStatus,
    ExtractionStatus,
    PageText,
    TextPage,
)
from viesett.tools.evaluate_corpus import evaluate_corpus

SOIL = AnalysisKind.SOIL_CERTIFICATE
CO = AnalysisKind.SYNDIC_INFORMATION
INFO = AnalysisKind.PROPERTY_INFORMATION
PARCEL = "11001B0001/00S000"
OTHER = "11001B0009/00G004"
COVER = (
    "Voorblad voor de synthetische bijlagen bij het dossier. Raadpleeg ook de volgende bladzijden."
)
CERT = (
    "Bodem-attest\nUitgereikt door: OVAM\nBodemattestnummer:\nTEST-75\n"
    "Datum van afgifte: 16.02.2025\nCaPaKey: " + PARCEL + "\n"
    "Deze grond is niet opgenomen in het Grondeninformatie-register.\n"
    "Deze grond is geen risicogrond.\n"
)
DETAILS = (
    "Bodemkwaliteit: Bodemverontreiniging kan niet worden uitgesloten.\n"
    "Onderzoeksreferentie: OBO-907\nEr is een oriënterend bodemonderzoek uitgevoerd.\n"
    "Gebruiksbeperkingen van toepassing.\nEr zijn verdere maatregelen nodig.\n"
    "Dit bodemattest betreft een deel van het perceel."
)
BUNDLE = (
    "Inlichtingenfiche van de syndicus\nVME: Residentie Fictief\n"
    "Adres van het gebouw:\nTeststraat 42, 9000 Gent\nKavel: A1\n"
    "Documentdatum: 15/01/2026\nToestand per: 31/12/2025\n"
    "Financiële gegevens gebouw\nFonds | Kavel | Gebouw\n"
    "Werkfonds | EUR 0,00 | EUR 5.300,05\nReservefonds | - | EUR 21.000,00\n"
    "Privatieve kavel\nOpenstaande schulden verkoper: nihil\n"
)
DECISIONS = (
    "Werken en beslissingen\nDatum AV: 2025-11-20\n"
    "Agendapunt 2: lift\nBeslissing: voorgesteld\nRaming werken: EUR 6500,00\n"
    "Agendapunt 5: dak\nBeslissing: goedgekeurd\nGoedgekeurde uitgave: EUR 8400,00\n"
    "Procedures en geschillen\nHangend geschil 4: gevel\n"
)
REQUEST = (
    "Informatievraag: Omgevingsrapport\nGegevens opvraging\nDatum aanvraag: 02/04/2025\n"
    "Perceelnummer: " + PARCEL + "\nKaartweergave\nLegenda: OVAM Grondeninformatieregister"
)


def pages(*texts: str) -> PageText:
    return PageText(pages=[TextPage(number=i, text=s) for i, s in enumerate(texts, 1)])


@pytest.mark.parametrize(
    "heading", ["B0demattest", "Bodem attest", "Bodem-\nattest", "Bodem\u00adattest"]
)
def test_soil_cover_and_ocr_heading_preserve_original_spans(heading: str) -> None:
    data = pages(COVER, CERT.replace("Bodem-attest", heading), DETAILS)
    assert classify(data).predicted_kind == SOIL
    fields = extract_fields(data, SOIL)
    values = {f.key.removeprefix("document.soil."): f.value for f in fields}
    assert (
        values.items()
        >= {
            "certificate_id": "TEST-75",
            "issuer": "OVAM",
            "issue_date": "2025-02-16",
            "parcel.capakey": PARCEL,
            "gir_recorded": False,
            "risk_ground": False,
            "investigation_reference": "OBO-907",
            "investigation_status": "INVESTIGATED",
            "conclusion_status": "QUALIFIED",
            "restriction": "RESTRICTIONS_REPORTED",
            "follow_up": "FURTHER_MEASURES",
            "scope": "PARTIAL_PARCEL",
        }.items()
    )
    for f in fields:
        span = data.pages[f.page - 1].text[f.start : f.end]
        assert span.strip() and f.parser_version == "soil:2.0.0"
        if f.value == "QUALIFIED":
            assert f.page == 3 and "niet worden uitgesloten" in span
        if f.value == "TEST-75":
            assert f.page == 2 and span == f.value


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("Er zijn geen gegevens beschikbaar over de bodemkwaliteit.", "NO_INFORMATION"),
        ("Bodemkwaliteit: Geen informatie beschikbaar", "NO_INFORMATION"),
        ("OVAM heeft geen gegevens over bodemverontreiniging.", "NO_INFORMATION"),
        ("OVAM heeft geen aanwijzingen voor bodemverontreiniging.", "NO_ADVERSE_REPORTED"),
        ("Op deze grond werd bodemverontreiniging vastgesteld.", "CONTAMINATION_REPORTED"),
        ("Bodemverontreiniging is niet uitgesloten.", "QUALIFIED"),
        ("Geen informatie beschikbaar", None),
        ("Er is bodemverontreiniging vastgesteld indien dit later wordt bewezen.", None),
        ("Er is geen bodemverontreiniging vastgesteld volgens de verkoper.", None),
        ("OVAM heeft voor deze grond geen gegevens uit de gemeentelijke inventaris.", None),
    ],
)
def test_soil_conclusions_are_not_interchangeable(statement: str, expected: str | None) -> None:
    data = pages(CERT, statement)
    values = {f.key: f.value for f in extract_fields(data, SOIL)}
    assert values.get("document.soil.conclusion_status") == expected
    assert "document.soil.uncontaminated" not in values


def test_soil_conflicts_and_unreliable_dates_never_pick_first() -> None:
    data = pages(
        CERT.replace("16.02.2025", "30.02.2025"),
        DETAILS,
        "Er is bodemverontreiniging vastgesteld.\nCaPaKey: " + OTHER,
    )
    fields = extract_fields(data, SOIL)
    keys = {f.key for f in fields}
    assert {f.value for f in fields if f.key.endswith("capakey")} == {PARCEL, OTHER}
    assert {"document.soil.issue_date", "document.soil.conclusion_status"}.isdisjoint(keys)
    assert {f.page for f in fields if f.key.endswith("conflict")} == {2, 3}
    coverage = field_coverage(data, SOIL, keys)
    assert coverage and coverage["document.soil.issue_date"] == "UNRELIABLE"
    assert (
        assess_quality(SOIL, ExtractionStatus.READY, keys, AssociationStatus.MATCHED)[0]
        == "PARTIAL"
    )


@pytest.mark.parametrize(
    "text",
    [
        "OVAM\nKadastrale gegevens\nCaPaKey: " + PARCEL,
        "Te koop met bodemattest en OVAM document. Risicogrond?",
        "Informatie van de syndicus",
        "VME\nWerkfonds: EUR 100,00\nReservefonds: EUR 120,00",
        "Informatievraag: Omgevingsrapport\nGeen verdere details",
        "Bodemattest\nOVAM\nEnergieprestatiecertificaat\nVEKA",
        REQUEST + "\nBodemattest\nOVAM",
        "VME\nBalans\nSyndicusinformatie",
    ],
)
def test_unrelated_or_competing_headings_remain_unknown(text: str) -> None:
    assert classify(pages(text)).predicted_kind == AnalysisKind.UNKNOWN


@pytest.mark.parametrize("manual", [SOIL, CO])
def test_request_cannot_be_promoted_by_dropdown(manual: AnalysisKind) -> None:
    data = pages(REQUEST)
    prediction = classify(data)
    assert prediction.predicted_kind == effective_kind(prediction, manual) == INFO
    assert not extract_fields(data, manual)
    fields = extract_fields(data, INFO)
    assert {f.value for f in fields} == {"ENVIRONMENT", PARCEL, "2025-04-02"}
    coverage = field_coverage(data, INFO, {f.key for f in fields})
    assert coverage and coverage["document.information.map_verdict"] == "UNSUPPORTED"


def test_syndic_columns_zero_and_decisions_are_separate() -> None:
    data = pages(COVER, BUNDLE, DECISIONS)
    assert classify(data).predicted_kind == CO
    fields, metadata = extract_co(data, CO)
    assert metadata.extractor_version == "syndic:2.0.0"
    assert {(f.context, f.value) for f in fields if f.key.endswith("working_capital")} == {
        ("LOT", "0.00"),
        ("BUILDING", "5300.05"),
    }
    reserve = [f for f in fields if f.key.endswith("reserve_capital")]
    assert len(reserve) == 1 and reserve[0].context == "BUILDING"
    assert reserve[0].value == "21000.00" and reserve[0].currency == "EUR"
    assert str(reserve[0].effective_date) == "2025-12-31"
    assert reserve[0].section == "BUILDING" and reserve[0].page == 2
    assert "21.000,00" in BUNDLE[reserve[0].start : reserve[0].end]
    assert {f.value for f in fields if f.key.endswith("document_date")} == {"2026-01-15"}
    assert {f.value for f in fields if f.key.endswith("arrears_none")} == {True}
    assert {f.value for f in fields if f.group == "work_2"} >= {"PROPOSED", "LIFT", "6500.00"}
    assert {f.value for f in fields if f.group == "work_5"} >= {"APPROVED", "ROOF", "8400.00"}
    assert all(f.page == 3 and f.section == "WORKS" for f in fields if f.group.startswith("work_"))
    assert any(f.section == "LITIGATION" and f.value == "PENDING" for f in fields)
    keys = {f.key for f in fields}
    assert (
        assess_quality(CO, ExtractionStatus.READY, keys, AssociationStatus.MATCHED)[0] == "PARTIAL"
    )


def test_unknown_columns_and_multiple_dates_fail_closed() -> None:
    data = pages(
        BUNDLE.replace("Kavel | Gebouw", "Vorig | Nu")
        + "Toestand op: 2024-06-02\nReservekapitaal:\nEUR 70,00\nGrootboek\n"
    )
    fields, meta = extract_co(data, CO)
    assert meta.parse_status == "PARTIALLY_PARSED"
    assert not any(f.key.endswith("working_capital") for f in fields)
    assert [f.effective_date for f in fields if f.key.endswith("reserve_capital")] == [None]
    coverage = field_coverage(data, CO, {f.key for f in fields})
    assert coverage and coverage["document.co.ledger_reconciliation"] == "UNSUPPORTED"
    assert coverage["document.co.working_capital"] == "UNRELIABLE"
    assert coverage["document.co.balance_reference"] == "NOT_OBSERVED"


async def test_private_semantic_harness_checks_values_pages_and_scope(tmp_path: Path) -> None:
    one = entry("cert", "cert.pdf", SOIL.value)
    one.update(
        expected_observations=[
            {"key": "document.soil.risk_ground", "page": 1, "value": False},
            {"key": "document.soil.risk_ground", "page": 1, "value": 0},
            {"key": "document.soil.scope", "page": 2, "value": "PARTIAL_PARCEL"},
            {"key": "document.soil.issue_date", "page": 2, "value": "2025-02-16"},
        ],
        forbidden_fields=["document.soil.advice"],
    )
    two = entry("bundle", "bundle.pdf", CO.value)
    two.update(
        expected_layout_class="MULTI_SECTION",
        manual_kind=CO.value,
        expected_observations=[
            {
                "key": "document.co.working_capital",
                "page": 1,
                "context": "BUILDING",
                "currency": "EUR",
                "value": "5300.05",
                "section": "BUILDING",
                "effective_date": "2025-12-31",
            }
        ],
        forbidden_fields=["document.co.budget"],
    )
    (tmp_path / "cert.pdf").write_bytes(text_pdf(CERT, DETAILS))
    (tmp_path / "bundle.pdf").write_bytes(text_pdf(BUNDLE.split("\n", 1)[1], DECISIONS))
    (tmp_path / "passport.pdf").write_bytes(text_pdf(SYNDIC_NL))
    manifest(tmp_path, [one, two, entry("excluded", "passport.pdf", CO.value)])
    result = await evaluate_corpus(tmp_path)
    assert result["evaluated_documents"] == 2
    families = result["families"]
    assert isinstance(families, dict)
    soil, co = families[SOIL], families[CO]
    assert isinstance(soil, dict) and isinstance(co, dict)
    assert soil["semantic_checks"] == 4 and soil["semantic_matches"] == 2
    assert co["classification_success"] == 0 and co["effective_family_success"] == 1
    assert co["semantic_matches"] == co["forbidden_field_hits"] == co["safety_excluded"] == 1
    assert not any(x in json.dumps(result) for x in ("5300.05", "TEST-75", PARCEL, "passport.pdf"))
