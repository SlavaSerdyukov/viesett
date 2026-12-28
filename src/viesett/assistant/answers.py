"""Server-owned text templates preserve the exact scope of each claim."""

from viesett.assistant.context import Selection, Snapshot
from viesett.assistant.contracts import Answer, Claim, Language
from viesett.assistant.provider import Fact, Plan, ProviderFailure
from viesett.services.buyer_questions import TEMPLATES

NAMES = {
    "information": ("Property information extract", "Vastgoedinformatie"),
    "electrical": ("Electrical inspection", "Elektrische keuring"),
    "asbestos": ("Asbestos certificate", "Asbestattest"),
    "epc": ("EPC", "EPC"),
    "soil": ("Soil certificate", "Bodemattest"),
    "flood": ("Waterinfo", "Waterinfo"),
    "co": ("Co-ownership", "Mede-eigendom"),
    "property": ("Property", "Pand"),
}
PROMPTS = {
    "information": (
        "Which information extracts were uploaded?",
        "Welke informatievragen zijn opgeladen?",
    ),
    "electrical": (
        "What needs checking in the electrical report?",
        "Wat moet ik in het elektrische verslag controleren?",
    ),
    "asbestos": ("What does the asbestos certificate say?", "Wat staat er in het asbestattest?"),
    "epc": ("Is the EPC rating confirmed?", "Is het EPC-label bevestigd?"),
    "flood": (
        "Does the Waterinfo report match this property?",
        "Hoort het Waterinfo-rapport bij dit pand?",
    ),
    "co": ("What should I check about co-ownership?", "Wat moet ik over mede-eigendom nakijken?"),
    "soil": ("What do we know about the soil?", "Wat weten we over de bodem?"),
    "missing": ("Which documents are missing?", "Welke documenten ontbreken?"),
    "offer": ("What should I clarify before an offer?", "Wat moet ik voor een bod verduidelijken?"),
    "conflict": ("Do the documents conflict?", "Spreken de documenten elkaar tegen?"),
    "notary": ("What should I ask the notary?", "Wat moet ik de notaris vragen?"),
}
ACTIONS = {
    "syndic": (
        "Ask the syndic for the latest approved accounts, meeting minutes "
        "and any calls for funds for your lot.",
        "Vraag de syndicus om de laatste goedgekeurde rekeningen, notulen "
        "en eventuele opvragingen voor uw kavel.",
    ),
    "information": (
        "Check the original extract and request the relevant certificate separately.",
        "Controleer het originele uittreksel en vraag het relevante attest apart op.",
    ),
    "electrical": (
        "Ask a qualified electrician to check the cited report and any repairs.",
        "Laat een erkend elektricien het verslag en eventuele herstellingen nakijken.",
    ),
    "asbestos": (
        "Ask the inspector which areas were examined and what measures are advised.",
        "Vraag de deskundige welke delen zijn onderzocht en welke maatregelen nodig zijn.",
    ),
    "epc": (
        "Request the complete EPC and verify the printed label and validity.",
        "Vraag het volledige EPC en controleer het gedrukte label en de geldigheid.",
    ),
    "flood": (
        "Verify the parcel key and building against the original Waterinfo report.",
        "Controleer perceelsleutel en gebouw in het originele Waterinfo-rapport.",
    ),
    "verify": (
        "Confirm the address, unit and parcel before relying on this document.",
        "Controleer adres, eenheid en perceel voor u op dit document vertrouwt.",
    ),
    "soil": (
        "Ask for the bodemattest covering each relevant parcel.",
        "Vraag het bodemattest voor elk relevant perceel.",
    ),
    "co": (
        "Ask the syndic for approved minutes, allocation keys and the latest accounts.",
        "Vraag de syndicus naar goedgekeurde notulen, verdeelsleutels en de laatste rekeningen.",
    ),
    "property": (
        "Compare the registered address with the deed.",
        "Vergelijk het geregistreerde adres met de akte.",
    ),
    "review": (
        "Review the original documents with the seller and your notary.",
        "Bespreek de originele documenten met de verkoper en uw notaris.",
    ),
    "seller": (
        "Ask the seller for current supporting documents.",
        "Vraag de verkoper om actuele bewijsstukken.",
    ),
    "agent": (
        "Ask the agent to confirm which documents apply to this property.",
        "Vraag de makelaar welke documenten bij dit pand horen.",
    ),
    "notary": (
        "Ask your notary which conditions apply to this transfer.",
        "Vraag uw notaris welke voorwaarden voor deze overdracht gelden.",
    ),
}
GAPS = {
    "different_results": (
        "The reports give different risk-ground indications. Verify the "
        "parcel and date before treating them as contradictory.",
        "De verslagen vermelden verschillende aanwijzingen voor "
        "risicogrond. Controleer perceel en datum voor u ze als "
        "tegenstrijdig leest.",
    ),
    "authenticity": (
        "Only readable certificate evidence is listed. Authenticity and "
        "validity still need checking.",
        "Alleen leesbare attestgegevens staan hier. Controleer de echtheid en geldigheid.",
    ),
    "method": (
        "The structured facts do not describe the inspection method. Check the original passage.",
        "De gestructureerde gegevens vermelden de onderzoeksmethode niet. "
        "Controleer de originele passage.",
    ),
    "order": (
        "First and second refer to upload order within this document type.",
        "Eerste en tweede volgen de uploadvolgorde binnen dit documenttype.",
    ),
    "order_unknown": (
        "I cannot reliably identify the requested files in upload order.",
        "Ik kan de gevraagde bestanden niet betrouwbaar op uploadvolgorde herkennen.",
    ),
    "compare_missing": (
        "A comparison needs readable evidence from both files.",
        "Voor een vergelijking zijn leesbare gegevens uit beide bestanden nodig.",
    ),
    "absent": (
        "No accessible document of this type is identified.",
        "Geen toegankelijk document van dit type herkend.",
    ),
    "partial": (
        "Only part of this document could be verified. Check the original.",
        "Slechts een deel kon worden gecontroleerd. Bekijk het origineel.",
    ),
    "unparsed": (
        "A file is available but its contents were not reliably extracted.",
        "Er is een bestand maar de inhoud werd niet betrouwbaar uitgelezen.",
    ),
    "unidentified": (
        "Some uploaded documents could not be identified. Review their type.",
        "Sommige opgeladen documenten zijn niet herkend. Controleer het type.",
    ),
    "no_association": (
        "There are no readable document facts to compare with the property.",
        "Er zijn geen leesbare documentgegevens om met het pand te vergelijken.",
    ),
    "distinct": (
        "These extracts do not establish a soil certificate or a syndic statement.",
        "Deze uittreksels bewijzen geen bodemattest of syndicusverklaring.",
    ),
    "map_only": (
        "Map legends are not findings about this property.",
        "Kaartlegendes zijn geen vaststellingen over dit pand.",
    ),
    "scope": (
        "Check the parcel, date and stated scope. Absence of contamination is not established.",
        "Controleer perceel, datum en bereik. Afwezigheid van verontreiniging is niet bewezen.",
    ),
    "liability": (
        "These are reported amounts. Buyer liability is undetermined.",
        "Dit zijn vermelde bedragen. Betalingsplicht van de koper staat niet vast.",
    ),
    "same": (
        "The compared copies show the same parcel key. Scope and dates may differ.",
        "De vergeleken exemplaren vermelden dezelfde perceelsleutel. "
        "Datum en bereik kunnen verschillen.",
    ),
    "different": (
        "The compared copies identify different parcels. Review each separately.",
        "De vergeleken exemplaren vermelden verschillende percelen. Bekijk elk afzonderlijk.",
    ),
    "comparison_unknown": (
        "Parcel comparison requires two clear, single-parcel references.",
        "Voor vergelijking zijn twee duidelijke vermeldingen van telkens één perceel nodig.",
    ),
    "conditional": (
        "Some checks may still apply. Confirm the conditions before requesting more documents.",
        "Sommige controles zijn voorwaardelijk. Bevestig eerst welke documenten nodig zijn.",
    ),
    "unverified": (
        "Your purchase context is unverified. Confirm the transaction with your notary.",
        "Uw onbevestigde aankoopcontext is voorlopig. Bevestig de overdracht bij uw notaris.",
    ),
    "balance": (
        "A usable copy of the latest approved balance sheet is still needed.",
        "Een bruikbare kopie van de laatste goedgekeurde balans ontbreekt nog.",
    ),
    "unknown": (
        "No reliable value is available in this selection.",
        "Deze selectie bevat geen betrouwbare waarde.",
    ),
    "label_unknown": (
        "The EPC label of this property cannot be confirmed from the available evidence.",
        "Het EPC-label van dit pand kan met de beschikbare informatie niet worden bevestigd.",
    ),
    "mismatch": (
        "An uploaded document covers another property or unit. It cannot meet this requirement.",
        "Een document gaat over een ander pand of een andere eenheid en voldoet hier niet.",
    ),
    "document_only": (
        "Document contents only. These details do not establish facts about this property.",
        "Dit staat enkel in het vermelde document. Het bevestigt geen feiten over dit pand.",
    ),
    "unconfirmed": (
        "The property match is unconfirmed. These values describe only the report.",
        "De koppeling aan het pand is onbevestigd. De waarden gelden enkel voor het verslag.",
    ),
    "stale": (
        "The register lookup needs refreshing. Verify document matches again.",
        "Vernieuw de registergegevens en controleer de koppeling opnieuw.",
    ),
    "required": (
        "The required check lacks usable current evidence.",
        "Voor deze vereiste controle ontbreekt bruikbaar actueel bewijs.",
    ),
    "no_grade": (
        "A letter grade could not be confirmed from this copy. A score alone is insufficient.",
        "Het letterlabel is niet bevestigd op dit exemplaar. Een score alleen volstaat niet.",
    ),
    "details": (
        "The exact violations are not established here. Check the original inspection details.",
        "De precieze inbreuken zijn hier niet vastgesteld. Bekijk het originele verslag.",
    ),
    "conflict": (
        "The dossier flags conflicting information. Do not rely on one version alone.",
        "Het dossier signaleert tegenstrijdige informatie. Vergelijk de versies.",
    ),
    "dated": (
        "Check dates: a report is historical or future-dated.",
        "Controleer de datums: een verslag is historisch of toekomstig.",
    ),
    "incomplete": (
        "The co-ownership information package is incomplete.",
        "Het informatiepakket over de mede-eigendom is onvolledig.",
    ),
    "unread": (
        "Reading is incomplete. Check the document status.",
        "De verwerking is onvolledig. Controleer de documentstatus.",
    ),
    "truncated": (
        "The selection is limited. Check the full dossier.",
        "De selectie is beperkt. Controleer het volledige dossier.",
    ),
}
LABELS = {
    "epc.label": ("Printed EPC label", "Gedrukt EPC-label"),
    "epc.energy_score": ("Printed EPC energy score", "Gedrukte EPC-energiescore"),
    "flood.p_score": ("Report P-score (parcel)", "P-score in het rapport (perceel)"),
    "flood.g_score": ("Report G-score (building)", "G-score in het rapport (gebouw)"),
    "co.share": ("Share printed in the document", "Aandeel in het document"),
    "co.decision_status": ("Recorded decision status", "Vermelde besluitstatus"),
}
BINARY = {
    "electrical.conforming": (
        (
            "The inspection report records non-compliance.",
            "Het keuringsverslag vermeldt niet-conformiteit.",
        ),
        ("The inspection report records compliance.", "Het keuringsverslag vermeldt conformiteit."),
    ),
    "asbestos.asbestos_safe": (
        (
            "The certificate says ‘niet-asbestveilig’ for the inspected scope.",
            "Het attest vermeldt ‘niet-asbestveilig’ voor de onderzochte delen.",
        ),
        (
            "The certificate says ‘asbestveilig’ for the inspected scope.",
            "Het attest vermeldt ‘asbestveilig’ voor de onderzochte delen.",
        ),
    ),
    "soil.risk_ground": (
        (
            "The certificate gives no indication of risk ground. This does not prove clean soil.",
            "Het attest vermeldt geen aanwijzing voor risicogrond. Dat bewijst geen schone bodem.",
        ),
        ("The certificate identifies risk ground.", "Het attest vermeldt risicogrond."),
    ),
}


def suggestions(view: Snapshot, language: Language) -> list[str]:
    codes = list(dict.fromkeys(item.topic for item in view.observations if item.topic in PROMPTS))
    if any(gap.endswith(".conflict") for gap in view.gaps):
        codes.insert(0, "conflict")
    if view.gaps or not codes or any(req.presence == "MISSING" for req in view.data.requirements):
        codes.insert(0, "missing")
    return [PROMPTS[code][language == "nl"] for code in codes[:6] + ["offer"]]


def wording(item: Fact, nl: bool) -> str:
    if item.field.endswith(".applicability"):
        status = {
            "REQUIRED": ("required by the dossier check", "vereist volgens de dossiercontrole"),
            "NOT_REQUIRED": ("not required by this check", "niet vereist volgens deze controle"),
            "NOT_YET_EFFECTIVE": ("not yet effective", "nog niet van kracht"),
            "CONDITIONAL": ("may apply; conditions unresolved", "mogelijk van toepassing"),
            "UNKNOWN": ("applicability unknown", "toepassing onbekend"),
        }[item.value][nl]
        return NAMES[item.field.split(".")[0]][nl] + ": " + status + "."
    if item.field == "property.address":
        return (
            "The address is recorded in the Flemish register.",
            "Het adres staat in het Vlaamse register.",
        )[nl]
    if item.field in BINARY:
        return BINARY[item.field][item.value == "True"][nl]
    if item.field == "co.decision_status":
        value = {
            "APPROVED": ("approved", "goedgekeurd"),
            "PROPOSED": ("proposed", "voorgesteld"),
            "REJECTED": ("rejected", "verworpen"),
            "POSTPONED": ("postponed", "uitgesteld"),
        }[item.value][nl]
        return LABELS[item.field][nl] + ": " + value
    return LABELS[item.field][nl] + ": " + item.value


def explain(focus: Fact, nl: bool) -> str:
    if focus.relationship not in {"MATCHED", "REGISTER", "RULE_CHECK"}:
        return (
            "Read this as a statement about the document until its property details are verified.",
            "Dit gaat enkel over het document totdat de pandgegevens zijn gecontroleerd.",
        )[nl]
    return {
        "information": (
            "These are informational extracts. Check each original for its scope.",
            "Dit zijn informatieve uittreksels. Controleer het bereik per document.",
        ),
        "electrical": (
            "An inspection describes the installation at the time of the visit. "
            "Check whether later work or a reinspection changes the picture.",
            "De keuring beschrijft de installatie op het moment van het bezoek. "
            "Ga na of er sindsdien werken of een herkeuring zijn geweest.",
        ),
        "asbestos": (
            "Check which parts were inspected before applying the conclusion to other areas.",
            "Ga na welke delen zijn onderzocht voordat u de conclusie ruimer toepast.",
        ),
        "flood": (
            "Read the parcel and building scores separately. Check which building was assessed.",
            "Lees perceel- en gebouwscore apart. Kijk welk gebouw werd beoordeeld.",
        ),
        "epc": (
            "Check the printed label and score separately, including which unit they cover.",
            "Bekijk label en score afzonderlijk en controleer voor welke eenheid ze gelden.",
        ),
        "soil": (
            "Check the certificate against every parcel included in the purchase.",
            "Vergelijk het attest met elk perceel dat u wilt kopen.",
        ),
        "co": (
            "An ownership share alone does not establish who owes a particular expense.",
            "Een eigendomsaandeel alleen bepaalt niet wie een bepaalde kost moet betalen.",
        ),
        "property": (
            "Use the register as a starting point for matching your documents.",
            "Gebruik het register als vertrekpunt om uw documenten te vergelijken.",
        ),
    }[focus.field.split(".")[0]][nl]


def render(view: Snapshot, selection: Selection, plan: Plan, *, simulated: bool) -> Answer:
    brief = selection.brief
    nl = brief.language == "nl"
    by_ref = {item.ref: item for item in brief.observations}
    if (
        len(plan.references) != len(by_ref)
        or set(plan.references) != set(by_ref)
        or plan.next_step not in brief.actions
    ):
        raise ProviderFailure()
    claims = [
        Claim(
            text=selection.local[ref][nl] if ref in selection.local else wording(by_ref[ref], nl),
            authority=by_ref[ref].authority,
            source=selection.sources[ref],
        )
        for ref in plan.references
    ]
    gaps = []
    for gap in brief.gaps:
        topic, code = gap.split(".")
        prefix = NAMES[topic][nl] + ": " if topic in NAMES else ""
        gaps.append(prefix + GAPS[code][nl])
    clarification = None
    for claim in claims:
        if claim.source.document_id in selection.ordinals:
            number = selection.ordinals[claim.source.document_id]
            claim.text = (
                (
                    ("First file", "Eerste bestand")
                    if number == 1
                    else ("Second file", "Tweede bestand")
                )[nl]
                + " · "
                + claim.text
            )
    if brief.intent == "clarify":
        summary = (
            "I need a little more context to check the right source.",
            "Ik heb wat meer context nodig om de juiste bron te controleren.",
        )[nl]
        clarification = (
            "Which report do you mean, for example the electrical inspection or the EPC?",
            "Welk verslag bedoelt u, bijvoorbeeld de elektrische keuring of het EPC?",
        )[nl]
    elif brief.intent == "certificates":
        summary = (
            (
                "These files contain readable certificate details.",
                "Deze bestanden bevatten leesbare attestgegevens.",
            )[nl]
            if claims
            else (
                "I could not identify a certificate from the available evidence.",
                "Ik kon geen attest herkennen aan de hand van de beschikbare gegevens.",
            )[nl]
        )
        for claim, ref in zip(claims, plan.references, strict=True):
            claim.text = NAMES[by_ref[ref].field.split(".")[0]][nl] + " · " + claim.text
    elif brief.intent == "method":
        summary = (
            "I cannot establish the method from the structured result alone. "
            "Look for the method and its limits in the report.",
            "De gestructureerde uitkomst alleen zegt niets over de methode. "
            "Bekijk de methode en de beperkingen in het verslag.",
        )[nl]
    elif brief.intent == "conflict" and "soil.different_results" in brief.gaps:
        summary = GAPS["different_results"][nl]
    elif brief.intent == "conflict" and any(gap.endswith(".conflict") for gap in brief.gaps):
        summary = (
            "The dossier flags a discrepancy. Compare the dates, scope and "
            "property details before relying on either version.",
            "Het dossier signaleert een verschil. Vergelijk datums, bereik en "
            "pandgegevens voor u op een van beide versies vertrouwt.",
        )[nl]
    elif brief.intent == "compare" and claims:
        summary = (
            "Compare the statements below within each report’s scope. A "
            "difference alone does not establish a contradiction.",
            "Vergelijk de vermeldingen binnen het bereik van elk verslag. Een "
            "verschil alleen bewijst geen tegenspraak.",
        )[nl]
    elif brief.intent == "priority" and claims:
        focus = by_ref[plan.references[0]]
        reason = (
            (
                "Check this first because the report records an adverse result.",
                "Controleer dit eerst omdat het verslag een ongunstige uitkomst vermeldt.",
            )[nl]
            if (focus.field, focus.value)
            in {
                ("electrical.conforming", "False"),
                ("asbestos.asbestos_safe", "False"),
                ("soil.risk_ground", "True"),
            }
            else (
                "Start by checking the scope of this evidence. I cannot rank the "
                "risks from these facts alone.",
                "Controleer eerst het bereik van deze gegevens. Hiermee kan ik de "
                "risico’s niet rangschikken.",
            )[nl]
        )
        summary = NAMES[focus.field.split(".")[0]][nl] + " · " + reason
    elif brief.intent == "simple" and claims:
        summary = ("In short — ", "Kort gezegd — ")[nl] + " ".join(c.text for c in claims[:2])
        if len(claims) > 2:
            summary += (
                " Check the remaining details below.",
                " Bekijk ook de overige gegevens hieronder.",
            )[nl]
    elif brief.intent == "syndic":
        summary = (
            "Ask which decisions affect your lot, what was approved and which "
            "contributions remain open.",
            "Vraag welke beslissingen uw kavel raken, wat is goedgekeurd en "
            "welke bijdragen nog openstaan.",
        )[nl]
    elif brief.intent == "missing" and gaps:
        summary = (
            "These items still need checking. Conditional checks depend on your situation.",
            "Deze punten vragen nog controle. Voorwaardelijke controles hangen af van uw situatie.",
        )[nl]
    elif brief.intent == "association" and claims:
        summary = (
            "Check the match shown for each cited document. One match cannot confirm the others.",
            "Controleer de koppeling bij elk document. Eén koppeling bevestigt de andere niet.",
        )[nl]
    elif brief.intent == "requirement" and claims:
        summary = (
            "These are dossier checks. Confirm the legal position with your notary.",
            "Dit zijn dossiercontroles. Bespreek de juridische toepassing met uw notaris.",
        )[nl]
    elif brief.intent in {"legal", "unsupported"}:
        summary = (
            "I cannot establish that from reviewed dossier guidance. Check with your notary.",
            "Dat kan ik niet uit de gecontroleerde dossierinformatie afleiden. Vraag uw notaris.",
        )[nl]
    elif brief.intent == "conflict" and not any(gap.endswith(".conflict") for gap in brief.gaps):
        summary = (
            "I cannot confirm a conflict here. That does not prove all documents agree.",
            "Ik kan geen conflict bevestigen. Dat bewijst niet dat alle documenten overeenkomen.",
        )[nl]
    elif (
        not claims
        and brief.topics
        and any(gap.endswith((".absent", ".unparsed", ".unread", ".partial")) for gap in brief.gaps)
    ):
        summary = next(
            text
            for gap, text in zip(brief.gaps, gaps, strict=True)
            if gap.endswith((".absent", ".unparsed", ".unread", ".partial"))
        )
        gaps.remove(summary)
        summary += (
            " There is not enough verified information to draw a property conclusion.",
            " Er is onvoldoende bevestigde informatie voor een conclusie over het pand.",
        )[nl]
    elif not claims:
        summary = (
            "There is not enough verified information to draw a property conclusion.",
            "Er is onvoldoende bevestigde informatie voor een conclusie over het pand.",
        )[nl]
    elif plan.emphasis == "check":
        summary = (
            "Start with these sources and follow-up checks.",
            "Begin met deze bronnen en vervolgcontroles.",
        )[nl]
    else:
        summary = explain(by_ref[plan.references[0]], nl)
    for primary in ("general.document_only", "epc.label_unknown"):
        if primary in brief.gaps:
            summary = GAPS[primary.split(".")[1]][nl]
            gaps = [line for line in gaps if not line.endswith(summary)]
            if primary == "general.document_only":
                for claim in claims:
                    claim.text = ("Document only · ", "Enkel document · ")[nl] + claim.text
            break
    if not gaps and not claims:
        gaps.append(
            ("No decisive evidence for this question.", "Geen sluitend bewijs voor deze vraag.")[nl]
        )
    questions = []
    for question in view.data.questions:
        if brief.intent in {"legal", "unsupported", "requirement", "clarify", "certificates"}:
            break
        if (
            brief.intent in {"agent", "seller", "notary", "syndic"}
            and question.target_role.lower() != brief.intent
        ):
            continue
        topic = question.key.split("-")[0]
        if brief.intent in {"missing", "conflict"} and not any(
            gap.startswith(topic + ".") for gap in brief.gaps
        ):
            continue
        if brief.topics and topic not in brief.topics:
            continue
        if question.key not in TEMPLATES and not question.key.startswith("epc-copy:"):
            continue
        if question.key in {"asbestos-measures", "electrical-works", "soil-risk"} and not any(
            item.field.startswith(topic + ".") and item.relationship == "MATCHED"
            for item in brief.observations
        ):
            continue
        questions.append(
            question.question_text_nl
            if nl and question.question_text_nl
            else question.question_text
        )
    steps = list(dict.fromkeys([brief.actions[0], plan.next_step]))
    if brief.intent in {"conflict", "requirement", "offer", "missing", "compare", "priority"}:
        steps.extend(step for step in brief.actions if step not in steps and step != "review")
        steps = steps[:4]
    if "verify" in brief.actions and "verify" not in steps:
        steps.insert(0, "verify")
    return Answer(
        summary=summary,
        claims=claims,
        uncertainties=gaps,
        actions=[ACTIONS[step][nl] for step in steps] if not clarification else [],
        clarification=clarification,
        buyer_questions=questions[:3],
        follow_up=PROMPTS["notary"][nl] if claims and brief.intent != "notary" else None,
        simulated=simulated,
    )
