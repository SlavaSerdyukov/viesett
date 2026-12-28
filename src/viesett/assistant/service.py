import asyncio
import hmac
import secrets
import time
from dataclasses import dataclass
from datetime import timedelta
from typing import Literal
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.ai.boundary import validate_processor
from viesett.assistant.answers import GAPS, NAMES, render, wording
from viesett.assistant.context import SENSITIVE, Selection, Snapshot, select_context, snapshot
from viesett.assistant.contracts import (
    Ask,
    ContextReview,
    Conversation,
    ConversationInfo,
    Mode,
    Turn,
)
from viesett.assistant.excerpts import extract
from viesett.assistant.grounding import DATES, MONEY
from viesett.assistant.journey import workflow_answer, workflow_intent
from viesett.assistant.narrative import (
    ContextProvider,
    ContextualOpenAI,
    Narrative,
    instructions,
    interpret,
)
from viesett.assistant.ollama import Ollama
from viesett.assistant.planning import PROMPT, Planner, QueryPlan, resolve, route, sensitive
from viesett.assistant.preparation import Prepared, prepare, prepare_question, sections
from viesett.assistant.provider import (
    OpenAI,
    Plan,
    Provider,
    ProviderFailure,
    Result,
    Simulated,
    local_plan,
)
from viesett.core.config import Settings
from viesett.db.assistant_models import AssistantUsage, BuyerConversation
from viesett.db.models import PolicyVersion, Processor, UserPolicyAcknowledgement, utcnow
from viesett.services.journey import board, tracking_version
from viesett.services.ownership import owned_workspace
from viesett.storage.private import PrivateObjectStorage

REVIEW_KEY = secrets.token_bytes(32)


@dataclass(frozen=True)
class Access:
    mode: Mode = "disabled"
    notice: str | None = None
    processor: str | None = None
    region: str | None = None
    review: tuple[str, ...] = ()


async def access(db: AsyncSession, config: Settings, demo: bool) -> Access:
    if config.assistant_provider == "ollama":
        if (
            config.environment == "production"
            or not config.assistant_local_reviewed
            or not config.assistant_retention_reviewed
            or config.application_workers != 1
        ):
            return Access("deterministic")
        return Access(
            "ollama", review=(config.assistant_local_model, str(config.assistant_sections_reviewed))
        )
    if config.assistant_provider == "simulated" and config.environment != "production":
        return Access("simulated")
    contextual = config.assistant_provider == "contextual"
    fallback = (
        Access("deterministic")
        if contextual or config.assistant_provider == "deterministic"
        else Access()
    )
    if (
        config.assistant_provider not in {"openai", "contextual"}
        or (contextual and not config.assistant_context_reviewed)
        or not config.assistant_model.strip()
        or not config.assistant_api_key
        or not config.assistant_api_key.get_secret_value().strip()
        or not config.assistant_retention_reviewed
        or demo
        or config.demo_mode
        or config.assistant_processor not in {"OpenAI Ireland Limited", "OpenAI OpCo, LLC"}
    ):
        return fallback
    processor = await db.scalar(
        select(Processor)
        .where(Processor.name == config.assistant_processor)
        .execution_options(populate_existing=True)
    )
    notice = await db.scalar(
        select(PolicyVersion).where(
            PolicyVersion.policy_type == "PRIVACY_NOTICE",
            PolicyVersion.current.is_(True),
            PolicyVersion.version == "2026-12-23-m91b",
        )
    )
    categories = {"question_topics", "structured_observations"}
    if contextual:
        categories.update({"minimized_question", "conversation_focus"})
        if config.assistant_sections_reviewed:
            categories.add("selected_passages")
    if (
        not processor
        or not notice
        or processor.purpose != ("buyer_assistant_context" if contextual else "buyer_assistant")
        or not processor.region.strip()
        or not categories <= set(processor.data_categories)
    ):
        return fallback
    try:
        validate_processor(processor, production=True)
    except ValueError:
        return fallback
    return Access(
        "contextual" if contextual else "openai",
        str(notice.id),
        processor.name,
        processor.region,
        (
            str(processor.id),
            processor.international_transfer_mechanism or "",
            config.assistant_model,
            str(config.assistant_sections_reviewed),
            *sorted(processor.data_categories),
        ),
    )


def info(row: BuyerConversation) -> ConversationInfo:
    return ConversationInfo.model_validate(
        {
            "id": row.id,
            "language": row.language,
            "updated_at": row.updated_at,
            "title": str(row.turns[0]["question"])[:80] if row.turns else "",
        }
    )


def conversation(
    row: BuyerConversation, revision: str | None = None, workflow_version: str = ""
) -> Conversation:
    return Conversation(
        **info(row).model_dump(),
        workspace_id=row.workspace_id,
        turns=[
            Turn.model_validate(
                {
                    "question": turn["question"],
                    "answer": turn["answer"],
                    "created_at": turn["created_at"],
                    "stale": revision != turn["revision"]
                    or (
                        "workflow_version" in turn and workflow_version != turn["workflow_version"]
                    ),
                }
            )
            for turn in row.turns
        ],
    )


def active(config: Settings) -> Select[tuple[BuyerConversation]]:
    return select(BuyerConversation).where(
        BuyerConversation.updated_at > utcnow() - timedelta(days=config.assistant_retention_days)
    )


async def find(db: AsyncSession, config: Settings, wid: UUID, cid: UUID) -> BuyerConversation:
    row = await db.scalar(
        active(config)
        .where(BuyerConversation.workspace_id == wid, BuyerConversation.id == cid)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise HTTPException(404, "Not found")
    return row


async def purge_assistant(db: AsyncSession, config: Settings) -> None:
    await db.execute(
        delete(BuyerConversation).where(
            BuyerConversation.updated_at
            <= utcnow() - timedelta(days=config.assistant_retention_days)
        )
    )
    await db.execute(
        delete(AssistantUsage).where(AssistantUsage.created_at <= utcnow() - timedelta(days=1))
    )
    await db.commit()


async def reserve(
    db: AsyncSession, user: UUID, config: Settings, size: int, nonce: UUID | None = None
) -> UUID:
    if nonce and (await db.get(AssistantUsage, nonce)) is not None:
        raise HTTPException(409, "Review already used")
    now = utcnow()
    requests, used, running = (
        await db.execute(
            select(
                func.count().filter(AssistantUsage.created_at > now - timedelta(hours=1)),
                func.sum(func.coalesce(AssistantUsage.tokens, AssistantUsage.reserved)),
                func.count().filter(AssistantUsage.busy_until > now),
            ).where(
                AssistantUsage.user_id == user, AssistantUsage.created_at > now - timedelta(days=1)
            )
        )
    ).one()
    budget = size + config.assistant_output_tokens + 1536
    if (
        requests >= config.assistant_requests_per_hour
        or running >= config.assistant_concurrency
        or (used or 0) + budget > config.assistant_daily_tokens
    ):
        raise HTTPException(429, "Assistant limit reached")
    row = AssistantUsage(
        id=nonce or uuid4(),
        user_id=user,
        reserved=budget,
        busy_until=now + timedelta(seconds=config.assistant_timeout_seconds + 5),
    )
    db.add(row)
    await db.commit()
    return row.id


@dataclass(frozen=True)
class RequestState:
    view: Snapshot
    row: BuyerConversation
    selection: Selection
    gate: Access
    question: str
    history: list[str]


async def state(
    db: AsyncSession, user: UUID, wid: UUID, cid: UUID, data: Ask, config: Settings
) -> RequestState:
    question = data.question.strip()
    if (
        not question
        or len(data.question) > config.assistant_question_limit
        or (
            sensitive(question)
            if config.assistant_provider == "ollama"
            else SENSITIVE.search(question)
        )
    ):
        raise HTTPException(422, "Use a short question without personal details")
    await owned_workspace(db, user, wid)
    await find(db, config, wid, cid)
    await db.commit()
    view = await snapshot(db, user, wid)
    row = await find(db, config, wid, cid)
    if len(row.turns) >= 40 or view.data.workspace.status != "ACTIVE":
        raise HTTPException(409, "Start a new conversation in an active dossier")
    gate = await access(db, config, view.data.is_demo)
    if gate.mode == "disabled":
        raise HTTPException(503, "Assistant disabled")
    recent = row.turns[-config.assistant_history_limit :] if config.assistant_history_limit else []
    history = [
        str(turn["topic"]) for turn in recent if turn["topic"] and turn["revision"] == view.revision
    ]
    return RequestState(
        view,
        row,
        select_context(view, question, info(row).language, history, config),
        gate,
        question,
        history,
    )


async def acknowledged(db: AsyncSession, user: UUID, gate: Access, data: Ask) -> None:
    if (
        data.notice != gate.notice
        or not gate.notice
        or not await db.scalar(
            select(UserPolicyAcknowledgement.id).where(
                UserPolicyAcknowledgement.user_id == user,
                UserPolicyAcknowledgement.policy_version_id == UUID(gate.notice),
            )
        )
    ):
        raise HTTPException(409, "Review the current privacy notice")


async def reviewed(
    db: AsyncSession,
    user: UUID,
    request: RequestState,
    config: Settings,
    storage: PrivateObjectStorage | None,
    confirmation: str | None,
) -> tuple[Prepared, UUID, str]:
    if workflow_intent(request.question):
        raise HTTPException(422 if confirmation is None else 409, "Use a local answer")
    if request.gate.mode != "contextual":
        raise HTTPException(409, "Contextual processing unavailable")
    now = int(time.time())
    nonce = uuid4()
    expires = now + 300
    if confirmation is not None:
        try:
            identifier, stamp, _ = confirmation.split(".")
            nonce = UUID(hex=identifier)
            expires = int(stamp)
            if not now < expires <= now + 300 or not confirmation.isascii():
                raise ValueError()
        except ValueError:
            raise HTTPException(409, "Review expired") from None
    prepared = None
    if prepare_question(request.question):
        hits = await sections(
            db, user, request.row.workspace_id, request.selection, config, storage
        )
        prepared = prepare(request.view, request.selection, request.question, nonce, hits, config)
    if not prepared:
        raise HTTPException(422 if confirmation is None else 409, "Use a local answer")
    # Bind the exact normalized payload and the private source mapping to one locked snapshot.
    row = request.row
    signed = repr(
        (
            nonce,
            expires,
            user,
            row.workspace_id,
            row.id,
            row.updated_at,
            len(row.turns),
            request.view.revision,
            request.gate,
            request.question,
            prepared.payload.model_dump_json(),
            prepared.sources,
            prepared.spans,
        )
    ).encode()
    ticket = f"{nonce.hex}.{expires}." + hmac.digest(REVIEW_KEY, signed, "sha256").hex()
    if confirmation is not None and not hmac.compare_digest(confirmation, ticket):
        raise HTTPException(409, "Review changed")
    return prepared, nonce, ticket


PRESENCE_LABELS = {
    **MONEY,
    **DATES,
    "co.share": ("Ownership share", "Eigendomsaandeel"),
    "co.category": ("Type of work", "Soort werken"),
    "co.decision_status": ("Meeting decision", "Beslissing van de vergadering"),
    "co.arrears_none": ("Arrears statement", "Verklaring achterstallen"),
    "co.approved_works_none": ("Approved works statement", "Verklaring goedgekeurde werken"),
    "co.litigation_none": ("Litigation statement", "Verklaring geschillen"),
    "co.litigation_status": ("Litigation status", "Status geschillen"),
    "soil.gir_recorded": ("Soil register statement", "Verklaring bodemregister"),
    "soil.conclusion_status": ("Conclusion", "Conclusie"),
    "soil.investigation_status": ("Investigation status", "Onderzoeksstatus"),
    "soil.restriction": ("Restrictions statement", "Verklaring beperkingen"),
    "soil.inventory_information": ("Inventory information", "Inventarisgegevens"),
    "soil.follow_up": ("Follow-up information", "Vervolginformatie"),
    "soil.scope": ("Scope", "Bereik"),
    "soil.parcel.capakey": ("Parcel reference", "Perceelsverwijzing"),
    "information.parcel.capakey": ("Parcel reference", "Perceelsverwijzing"),
    "information.report_type": ("Report type", "Verslagtype"),
}
QUALIFICATIONS = {
    "OFFICIAL": ("Official", "Officieel"),
    "DOCUMENTED": ("Documented", "Gedocumenteerd"),
    "INFERRED": ("Inferred", "Afgeleid"),
    "MATCHED": ("Property matched", "Pand gekoppeld"),
    "MISMATCH": ("Different property details", "Afwijkende pandgegevens"),
    "REGISTER": ("Register", "Register"),
    "RULE_CHECK": ("Dossier check", "Dossiercontrole"),
}


async def preview(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    cid: UUID,
    data: Ask,
    config: Settings,
    storage: PrivateObjectStorage,
) -> ContextReview:
    request = await state(db, user, wid, cid, data, config)
    prepared, _, ticket = await reviewed(db, user, request, config, storage, None)
    payload = prepared.payload
    nl = payload.language == "nl"
    facts = []
    for fact in payload.observations:
        label = NAMES[fact.field.split(".")[0]][nl]
        value = (
            (
                PRESENCE_LABELS.get(fact.field, ("Field", "Veld"))[nl]
                + (" · enkel aanwezigheid" if nl else " · presence only")
            )
            if fact.value == "PRESENT"
            else wording(fact, nl)
        )
        facts.append(
            " · ".join(
                filter(
                    None,
                    [
                        payload.documents.get(fact.ref, "").replace(
                            "File", "Bestand" if nl else "File"
                        ),
                        label,
                        value,
                        QUALIFICATIONS.get(fact.authority.value, ("Unverified", "Onbevestigd"))[nl],
                        QUALIFICATIONS.get(
                            fact.relationship, ("Match unconfirmed", "Koppeling onbevestigd")
                        )[nl],
                    ],
                )
            )
        )
    return ContextReview(
        question=payload.question,
        focus=[
            NAMES[t][nl]
            for group in payload.previous_topics
            for t in group.split("+")
            if t in NAMES
        ],
        observations=facts,
        limitations=[
            (NAMES[g.split(".")[0]][nl] + " · " if g.split(".")[0] in NAMES else "")
            + GAPS[g.split(".")[1]][nl]
            for g in payload.gaps
        ],
        excerpts=[
            p.document.replace("File", "Bestand" if nl else "File") + " · " + p.text
            for p in payload.passages
        ],
        processor=str(request.gate.processor),
        region=str(request.gate.region),
        notice=str(request.gate.notice),
        confirmation=ticket,
    )


async def ask(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    cid: UUID,
    data: Ask,
    config: Settings,
    provider: Provider | None = None,
    contextual_provider: ContextProvider | None = None,
    storage: PrivateObjectStorage | None = None,
    local_provider: Planner | None = None,
) -> Conversation:
    request = await state(db, user, wid, cid, data, config)
    view, row, selection, gate = request.view, request.row, request.selection, request.gate
    previous, count = row.updated_at, len(row.turns)
    brief = selection.brief
    prepared = None
    nonce = None
    if data.confirmation is not None:
        prepared, nonce, _ = await reviewed(db, user, request, config, storage, data.confirmation)
    workflow = workflow_intent(request.question)
    if not workflow and (prepared or gate.mode == "openai"):
        await acknowledged(db, user, gate, data)
    simulated = gate.mode == "simulated"
    local = gate.mode in {"deterministic", "contextual"} or (
        gate.mode == "openai" and "general.document_only" in brief.gaps
    )
    plan = local_plan(brief)
    answer = render(view, selection, plan, simulated=simulated)
    answer.origin = "simulation" if simulated else "local"
    if workflow:
        journey = await board(db, view.data)
        answer = workflow_answer(journey.view(), view.data, workflow, brief.language)
    elif gate.mode == "ollama":
        routing = route(view, request.question, brief.language, request.history, config)
        selection = routing.selection
        outcome: Literal["local", "local_plan", "local_plan_mock", "local_fallback"] = "local"
        if routing.query:
            usage = await reserve(db, user, config, len(routing.query.model_dump_json().encode()))
            tokens = None
            try:
                engine = local_provider or Ollama(config.assistant_local_model)
                async with asyncio.timeout(
                    min(config.assistant_timeout_seconds, config.request_timeout_seconds * 0.75)
                ):
                    result = await engine.generate(
                        PROMPT, routing.query, QueryPlan, min(192, config.assistant_output_tokens)
                    )
                tokens = result.tokens
                selection = resolve(view, routing, result, config)
                outcome = "local_plan_mock" if local_provider is not None else "local_plan"
            except (TimeoutError, httpx.HTTPError, ProviderFailure, ValueError, RecursionError):
                outcome = "local_fallback"
            finally:
                await db.execute(
                    update(AssistantUsage)
                    .where(AssistantUsage.id == usage)
                    .values(tokens=tokens, busy_until=None)
                )
                await db.commit()
            db.expire_all()
            current = await snapshot(db, user, wid)
            row = await find(db, config, wid, cid)
            if (
                row.updated_at != previous
                or len(row.turns) != count
                or current.revision != view.revision
                or gate != await access(db, config, current.data.is_demo)
            ):
                raise HTTPException(409, "Dossier or conversation changed")
        brief = selection.brief
        answer = render(view, selection, local_plan(brief), simulated=outcome == "local_plan_mock")
        answer.origin = outcome
        if brief.intent == "method":
            hits = await sections(db, user, wid, selection, config, storage)
            excerpt = extract(answer, view, selection, hits)
            if len(excerpt.model_dump_json().encode()) <= config.assistant_output_bytes:
                answer = excerpt
    elif brief.intent not in {"unsupported", "legal", "clarify"}:
        size = len(brief.model_dump_json().encode())
        if prepared:
            size = (
                len(prepared.payload.model_dump_json().encode())
                + len(instructions(prepared.payload).encode())
                + len(str(Narrative.model_json_schema()).encode())
            )
        usage = await reserve(db, user, config, size, nonce)
        tokens = None
        try:
            async with asyncio.timeout(
                min(config.assistant_timeout_seconds, config.request_timeout_seconds * 0.75)
            ):
                if prepared:
                    adapter = contextual_provider or ContextualOpenAI(config)
                    result = await adapter.explain(prepared.payload.model_copy(deep=True))
                elif local:
                    result = Result(plan.model_dump_json().encode(), 0)
                else:
                    planner = provider or (Simulated() if simulated else OpenAI(config))
                    result = await planner.generate(brief.model_copy(deep=True))
            tokens = result.tokens
            if len(result.content) > config.assistant_output_bytes:
                raise ProviderFailure()
            if prepared:
                candidate = interpret(
                    answer, prepared, result, mock=contextual_provider is not None
                )
                if len(candidate.model_dump_json().encode()) > config.assistant_output_bytes:
                    raise ProviderFailure()
                answer = candidate
            elif not local:
                plan = Plan.model_validate_json(result.content, strict=True)
                answer = render(view, selection, plan, simulated=simulated)
                answer.origin = "simulation" if simulated else "structured"
        except Exception as error:
            if not prepared:
                if isinstance(error, (TimeoutError, httpx.TimeoutException)):
                    raise HTTPException(504, "Assistant timeout") from None
                status = error.status if isinstance(error, ProviderFailure) else 502
                raise HTTPException(status, "Assistant unavailable") from None
            answer.uncertainties.append(
                (
                    "The external explanation could not be verified. Only the local "
                    "answer is shown.",
                    "De externe uitleg kon niet worden gecontroleerd. U ziet alleen "
                    "het lokale antwoord.",
                )[brief.language == "nl"]
            )
        finally:
            await db.execute(
                update(AssistantUsage)
                .where(AssistantUsage.id == usage)
                .values(tokens=tokens, busy_until=None)
            )
            await db.commit()
        db.expire_all()
        current = await snapshot(db, user, wid)
        row = await find(db, config, wid, cid)
        if (
            row.updated_at != previous
            or len(row.turns) != count
            or current.revision != view.revision
            or gate != await access(db, config, current.data.is_demo)
        ):
            raise HTTPException(409, "Dossier or conversation changed")
        if prepared or gate.mode == "openai":
            await acknowledged(db, user, gate, data)
    if len(answer.model_dump_json().encode()) > config.assistant_output_bytes:
        raise HTTPException(422, "Narrow the question")
    row.updated_at = utcnow()
    focus = [] if workflow else brief.topics
    if not workflow and not focus and brief.intent == "priority" and brief.observations:
        focus = [brief.observations[0].field.split(".")[0]]
    version = await tracking_version(db, wid)
    row.turns = [
        *row.turns,
        {
            "question": request.question,
            "answer": answer.model_dump(mode="json"),
            "created_at": row.updated_at.isoformat(),
            "revision": view.revision,
            **({"workflow_version": version} if workflow else {}),
            "topic": "+".join(focus),
        },
    ]
    response = conversation(row, view.revision, version)
    await db.commit()
    return response
