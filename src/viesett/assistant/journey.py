"""Read-only, deterministic workflow questions. Never included in provider context."""

import re

from viesett.assistant.contracts import Answer, AssistantSource, Language
from viesett.domain.journey import Action, PurchaseJourney
from viesett.domain.product import DossierSnapshotResponse
from viesett.services.journey_actions import CLOSED

PATTERNS = {
    "next": (
        r"(?:what (?:should|can) i do next|what(?:'s| is) (?:my )?next(?: "
        r"step)?|wat (?:moet|kan) ik nu doen|wat is (?:mijn |de )?volgende "
        r"stap)"
    ),
    "waiting": (
        r"(?:(?:which|what) documents? (?:am i (?:still )?waiting for|have i "
        r"requested|are (?:still )?outstanding)|op welke documenten wacht ik(?: "
        r"nog)?|welke documenten heb ik (?:al )?(?:aangevraagd|opgevraagd))"
    ),
    "issues": (
        r"(?:(?:which|what) (?:issues|findings) (?:have i (?:not "
        r"investigated|not reviewed) yet|are (?:still )?open)|welke "
        r"(?:punten|problemen|bevindingen) (?:heb ik nog niet onderzocht|staan "
        r"nog open))"
    ),
    "seller": (
        r"(?:what (?:should|can) i ask the seller|wat (?:moet|kan) ik (?:aan "
        r")?de verkoper vragen)"
    ),
    "notary": (
        r"(?:what (?:information )?should i prepare for (?:my|the) notary|wat "
        r"moet ik (?:voorbereiden voor (?:mijn|de) notaris|voor (?:mijn|de) "
        r"notaris voorbereiden))"
    ),
    "completed": (
        r"(?:(?:which|what) (?:requested )?(?:actions|tasks) (?:have (?:i "
        r")?(?:already )?(?:been )?completed|are (?:already "
        r")?(?:done|complete))|welke (?:taken|acties) (?:heb ik (?:al "
        r")?afgerond|zijn (?:al )?afgerond))"
    ),
}
HEADINGS = {
    "next": ("Next steps in your purchase journey", "Volgende stappen in je aankooptraject"),
    "waiting": (
        "Documents you marked as requested or awaiting a reply",
        "Documenten die je hebt opgevraagd of waarop je wacht",
    ),
    "issues": ("Issues still open on your list", "Open punten op je lijst"),
    "seller": ("Open questions for the seller", "Open vragen voor de verkoper"),
    "notary": (
        "For the notary, check the attachments and these open points",
        "Controleer voor de notaris de bijlagen en deze open punten",
    ),
    "completed": ("Actions you marked complete", "Acties die je als afgerond markeerde"),
}


def workflow_intent(question: str) -> str | None:
    clean = " ".join(question.casefold().rstrip("?.! ").split())
    return next((key for key, pattern in PATTERNS.items() if re.fullmatch(pattern, clean)), None)


def relevant(a: Action, intent: str) -> bool:
    if intent == "completed":
        return a.status == "COMPLETED"
    if a.status in CLOSED:
        return False
    if intent == "waiting":
        return a.kind in {"REQUEST", "COPY"} and a.status in {"REQUESTED", "AWAITING"}
    if intent == "issues":
        return a.kind in {"ASSOCIATION", "ISSUE", "CONFLICT"} or (
            a.kind == "QUESTION" and bool(a.finding_ids)
        )
    if intent == "seller":
        return a.recipient == "SELLER" and bool(a.request)
    if intent == "notary":
        return a.recipient == "NOTARY" or a.kind in {"REQUEST", "CONFLICT", "ASSOCIATION"}
    return True


def workflow_answer(
    view: PurchaseJourney, data: DossierSnapshotResponse, intent: str, language: Language
) -> Answer:
    nl = language == "nl"
    items = [a for a in view.actions if a.options and relevant(a, intent)]
    personal = sum(a.kind == "PERSONAL" for a in items)
    listed = [a for a in items if a.kind != "PERSONAL"]
    selected = listed[:5]
    lines = []
    sources = []
    for a in selected:
        title = a.title_nl if nl else a.title
        text = a.request_nl if nl else a.request
        lines.append((text if text and intent in {"seller", "notary"} else title)[:400])
        for s in a.sources:
            if s.document_id:
                ref = AssistantSource(
                    label=s.label,
                    document_id=s.document_id,
                    page=s.page,
                    association=next(
                        (d.association for d in data.documents if d.id == s.document_id), None
                    ),
                )
                if ref not in sources:
                    sources.append(ref)
                break
    if personal:
        lines.append(
            (
                f"Personal actions in your private list · {personal}",
                f"Eigen acties op je privélijst · {personal}",
            )[nl]
        )
    if any(not a.options for a in view.actions):
        lines.append(("Some checks are still processing.", "Enkele controles zijn nog bezig.")[nl])
    if len(listed) > 5 or view.limited:
        lines.append(
            (
                "Showing a selection. Check the full dossier.",
                "Dit is een selectie. Controleer het volledige dossier.",
            )[nl]
        )
    if not lines:
        lines.append(
            (
                "No matching actions are currently listed.",
                "Momenteel zijn er geen passende acties.",
            )[nl]
        )
    return Answer(
        summary=HEADINGS[intent][nl],
        claims=[],
        actions=lines,
        journey_sources=sources,
        uncertainties=[
            (
                "These are your tracking statuses. A request or a completed "
                "task does not verify a document, resolve a finding or confirm legal readiness.",
                "Dit is je eigen opvolging. Een aanvraag of afgeronde taak "
                "bevestigt geen document, bevinding of juridische gereedheid.",
            )[nl]
        ],
        buyer_questions=[],
        follow_up=None,
        simulated=False,
        origin="journey",
    )
