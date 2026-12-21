import asyncio
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import httpx
from fastapi import HTTPException
from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from viesett.ai.boundary import validate_processor
from viesett.assistant.answers import render
from viesett.assistant.context import SENSITIVE, select_context, snapshot
from viesett.assistant.contracts import Ask, Conversation, ConversationInfo, Mode, Turn
from viesett.assistant.provider import OpenAI, Plan, Provider, ProviderFailure, Simulated
from viesett.core.config import Settings
from viesett.db.assistant_models import AssistantUsage, BuyerConversation
from viesett.db.models import PolicyVersion, Processor, UserPolicyAcknowledgement, utcnow
from viesett.services.ownership import owned_workspace


@dataclass(frozen=True)
class Access:
    mode: Mode = "disabled"
    notice: str | None = None
    processor: str | None = None
    region: str | None = None


async def access(db: AsyncSession, config: Settings, demo: bool) -> Access:
    if config.assistant_provider == "simulated" and config.environment != "production":
        return Access("simulated")
    if (
        config.assistant_provider != "openai"
        or not config.assistant_model.strip()
        or not config.assistant_api_key
        or not config.assistant_api_key.get_secret_value().strip()
        or not config.assistant_retention_reviewed
        or demo
        or config.demo_mode
        or config.assistant_processor not in {"OpenAI Ireland Limited", "OpenAI OpCo, LLC"}
    ):
        return Access()
    processor = await db.scalar(
        select(Processor)
        .where(Processor.name == config.assistant_processor)
        .execution_options(populate_existing=True)
    )
    notice = await db.scalar(
        select(PolicyVersion).where(
            PolicyVersion.policy_type == "PRIVACY_NOTICE",
            PolicyVersion.current.is_(True),
            PolicyVersion.version == "2026-12-20-m9",
        )
    )
    if (
        not processor
        or not notice
        or processor.purpose != "buyer_assistant"
        or not processor.region.strip()
        or not {"question_topics", "structured_observations"} <= set(processor.data_categories)
    ):
        return Access()
    try:
        validate_processor(processor, production=True)
    except ValueError:
        return Access()
    return Access("openai", str(notice.id), processor.name, processor.region)


def info(row: BuyerConversation) -> ConversationInfo:
    return ConversationInfo.model_validate(
        {
            "id": row.id,
            "language": row.language,
            "updated_at": row.updated_at,
            "title": str(row.turns[0]["question"])[:80] if row.turns else "",
        }
    )


def conversation(row: BuyerConversation, revision: str | None = None) -> Conversation:
    return Conversation(
        **info(row).model_dump(),
        workspace_id=row.workspace_id,
        turns=[
            Turn.model_validate(
                {
                    "question": turn["question"],
                    "answer": turn["answer"],
                    "created_at": turn["created_at"],
                    "stale": revision != turn["revision"],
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


async def reserve(db: AsyncSession, user: UUID, config: Settings, size: int) -> UUID:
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
        user_id=user,
        reserved=budget,
        busy_until=now + timedelta(seconds=config.assistant_timeout_seconds + 5),
    )
    db.add(row)
    await db.commit()
    return row.id


async def ask(
    db: AsyncSession,
    user: UUID,
    wid: UUID,
    cid: UUID,
    data: Ask,
    config: Settings,
    provider: Provider | None = None,
) -> Conversation:
    question = data.question.strip()
    if (
        not question
        or len(data.question) > config.assistant_question_limit
        or SENSITIVE.search(question)
    ):
        raise HTTPException(422, "Use a short question without personal details")
    await owned_workspace(db, user, wid)
    await find(db, config, wid, cid)
    await db.commit()
    view = await snapshot(db, user, wid)
    row = await find(db, config, wid, cid)
    previous = row.updated_at
    count = len(row.turns)
    if len(row.turns) >= 40 or view.data.workspace.status != "ACTIVE":
        raise HTTPException(409, "Start a new conversation in an active dossier")
    gate = await access(db, config, view.data.is_demo)
    if gate.mode == "disabled":
        raise HTTPException(503, "Assistant disabled")
    if gate.mode == "openai":
        if data.notice != gate.notice or not await db.scalar(
            select(UserPolicyAcknowledgement.id).where(
                UserPolicyAcknowledgement.user_id == user,
                UserPolicyAcknowledgement.policy_version_id == UUID(str(gate.notice)),
            )
        ):
            raise HTTPException(409, "Review the current privacy notice")
    history = [
        str(turn["topic"])
        for turn in row.turns
        if turn["topic"] and turn["revision"] == view.revision
    ]
    selection = select_context(view, question, info(row).language, history, config)
    brief = selection.brief
    simulated = gate.mode == "simulated"
    if brief.intent in {"unsupported", "legal"}:
        plan = Plan(references=[], next_step="notary", emphasis="missing")
    else:
        adapter = provider or (Simulated() if simulated else OpenAI(config))
        usage = await reserve(db, user, config, len(brief.model_dump_json().encode()))
        tokens = None
        try:
            async with asyncio.timeout(
                min(config.assistant_timeout_seconds, config.request_timeout_seconds * 0.75)
            ):
                result = await adapter.generate(brief.model_copy(deep=True))
            tokens = result.tokens
            if len(result.content) > config.assistant_output_bytes:
                raise ProviderFailure()
            plan = Plan.model_validate_json(result.content, strict=True)
        except (TimeoutError, httpx.TimeoutException):
            raise HTTPException(504, "Assistant timeout") from None
        except ProviderFailure as error:
            raise HTTPException(error.status, "Assistant unavailable") from None
        except Exception:
            raise HTTPException(502, "Assistant unavailable") from None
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
    try:
        answer = render(view, selection, plan, simulated=simulated)
    except ProviderFailure:
        raise HTTPException(502, "Unsupported answer") from None
    if len(answer.model_dump_json().encode()) > config.assistant_output_bytes:
        raise HTTPException(422, "Narrow the question")
    row.updated_at = utcnow()
    row.turns = [
        *row.turns,
        {
            "question": question,
            "answer": answer.model_dump(mode="json"),
            "created_at": row.updated_at.isoformat(),
            "revision": view.revision,
            "topic": "+".join(brief.topics),
        },
    ]
    response = conversation(row, view.revision)
    await db.commit()
    return response
