"""Deterministic requests tied to an open documentary or transaction question."""

from dataclasses import dataclass
from uuid import UUID

from viesett.domain.product import CitationResponse, DocumentSummaryResponse, QuestionResponse

VERSION = "buyer-questions:2.0.0"


@dataclass(frozen=True)
class Template:
    role: str
    en: str
    nl: str
    reason: str


TEMPLATES = {
    "electrical-conclusion": Template(
        "SELLER",
        "Can you confirm the result for this installation and share the conclusion page?",
        "Kunt u het besluit voor deze installatie bevestigen en de besluitpagina bezorgen?",
        "The report is available, but its final conclusion could not be established.",
    ),
    "electrical-works": Template(
        "SELLER",
        "Which electrical infringements are still outstanding? Could you share any evidence "
        "of corrective work completed since the inspection?",
        "Welke elektrische inbreuken zijn nog niet verholpen? Kunt u bewijs bezorgen "
        "van herstellingen die sinds de keuring zijn uitgevoerd?",
        "The report records a non-conforming inspection.",
    ),
    "electrical-purpose": Template(
        "SELLER",
        "What was the purpose of the supplied electrical inspection? Could you share a more "
        "recent inspection report if one exists?",
        "Wat was het doel van de bezorgde elektrische keuring? Kunt u een recenter "
        "keuringsverslag bezorgen als er een bestaat?",
        "The inspection’s relevance to this transfer needs confirmation.",
    ),
    "electrical-transfer": Template(
        "NOTARY",
        "Does this inspection qualify as the sale inspection for this transfer, and what "
        "date should be used to establish any applicable follow-up period?",
        "Geldt dit verslag als verkoopkeuring voor deze overdracht, en welke datum "
        "bepaalt een eventuele termijn voor herkeuring?",
        "Both the inspection context and the transaction determine any applicable period.",
    ),
    "asbestos-measures": Template(
        "SELLER",
        "Which asbestos-containing materials require attention according to the certificate? "
        "Could you share evidence of any recommended measures already taken?",
        "Welke asbesthoudende materialen vragen volgens het attest aandacht? "
        "Kunt u bewijs bezorgen van aanbevolen maatregelen die al zijn uitgevoerd?",
        "The supplied certificate records an adverse conclusion for its inspected scope.",
    ),
    "asbestos-certificate": Template(
        "SELLER",
        "Could you provide the current asbestos certificate and identify the parts of the "
        "property it covers?",
        "Kunt u het actuele asbestattest bezorgen en aangeven welke delen van het pand het omvat?",
        "The current validity or scope of the supplied certificate needs confirmation.",
    ),
    "asbestos-conflict": Template(
        "NOTARY",
        "Which supplied asbestos certificate applies to each part of the property, and "
        "which conclusion should be relied on for this transfer?",
        "Welk bezorgd asbestattest geldt voor elk deel van het pand, en welke conclusie "
        "is van toepassing voor deze overdracht?",
        "The supplied conclusions conflict within a comparable or unclear scope.",
    ),
    "soil-certificate": Template(
        "SELLER",
        "Could you provide any available soil certificates (bodemattesten) covering the "
        "property’s cadastral parcels?",
        "Kunt u de beschikbare bodemattesten bezorgen voor de kadastrale percelen van het pand?",
        "The supplied documents do not establish coverage for all selected parcels.",
    ),
    "soil-transfer": Template(
        "NOTARY",
        "Could you confirm whether this transfer requires a bodemattest and which "
        "cadastral parcels it must cover?",
        "Kunt u bevestigen of voor deze overdracht een bodemattest nodig is en "
        "voor welke kadastrale percelen?",
        "Whether the soil certificate requirement applies to this transfer is unresolved.",
    ),
    "soil-risk": Template(
        "NOTARY",
        "Does the documented risk-ground statement call for an investigation, exemption "
        "or another step for this transfer?",
        "Is door de vermelding van risicogrond voor deze overdracht een onderzoek, "
        "vrijstelling of andere stap nodig?",
        "A supplied soil certificate includes a risk-ground statement.",
    ),
    "flood-identity": Template(
        "AGENT",
        "Could you share a Waterinfo report that clearly identifies the relevant parcel "
        "and building, so we can match the P-score and G-score to the property?",
        "Kunt u een Waterinfo-rapport bezorgen waarin het perceel en het gebouw "
        "duidelijk zijn aangeduid, zodat we de P-score en G-score aan het pand kunnen koppelen?",
        "The supplied report does not establish a sufficiently precise property match.",
    ),
    "epc-transfer": Template(
        "NOTARY",
        "Does the renovation requirement apply to this transfer given the supplied EPC, "
        "and which deed date or exemption should be checked?",
        "Geldt de renovatieverplichting bij deze overdracht volgens het bezorgde EPC, "
        "en welke aktedatum of vrijstelling moet gecontroleerd worden?",
        "The renovation finding needs the transfer context and applicable exceptions checked.",
    ),
}

EPC_FIELDS = {
    "Property address": ("the property address", "het adres van het pand"),
    "Energy label": ("the energy label", "het energielabel"),
    "Energy score": ("the energy score", "de energiescore"),
    "Issue date": ("the issue date", "de afgiftedatum"),
}


def epc_request(document: DocumentSummaryResponse) -> tuple[str, Template] | None:
    missing = set(document.missing_fields)
    if document.association != "MATCHED":
        missing.add("Property address")
    fields = [field for field in EPC_FIELDS if field in missing]
    if not fields:
        return None
    pattern = "-".join(field.lower().replace(" ", "_") for field in fields)
    return f"epc-copy:{pattern}", Template(
        "SELLER",
        "Could you provide a legible EPC showing "
        + ", ".join(EPC_FIELDS[field][0] for field in fields)
        + "?",
        "Kunt u een leesbaar EPC bezorgen met "
        + ", ".join(EPC_FIELDS[field][1] for field in fields)
        + "?",
        "These details are missing or could not be confirmed from the supplied EPC.",
    )


def request(
    questions: dict[str, QuestionResponse],
    key: str,
    sources: list[CitationResponse],
    finding_id: UUID | None = None,
    *,
    template: Template | None = None,
) -> None:
    selected = template or TEMPLATES[key]
    question = questions.setdefault(
        key,
        QuestionResponse(
            key=key,
            target_role=selected.role,
            question_text=selected.en,
            question_text_nl=selected.nl,
            reason=selected.reason,
            template_version=VERSION,
            sources=[],
        ),
    )
    if finding_id and finding_id not in question.finding_ids:
        question.finding_ids.append(finding_id)
    for citation in sources:
        if citation not in question.sources:
            question.sources.append(citation)
