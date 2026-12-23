"""Paired v3 evaluation. Only the pinned fictional suite can enter this runner."""

import argparse
import asyncio
import hashlib
import json
import os
import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from viesett.assistant.answers import render
from viesett.assistant.context import Observation, Snapshot, select_context
from viesett.assistant.contracts import Answer, AssistantSource, Language
from viesett.assistant.narrative import (
    ContextProvider,
    ContextualMock,
    ContextualOpenAI,
    Narrative,
    instructions,
    interpret,
)
from viesett.assistant.preparation import Prepared, prepare
from viesett.assistant.provider import Plan, Simulated
from viesett.core.config import Settings
from viesett.domain.base import Schema
from viesett.domain.intelligence import AssociationStatus, PageReadability, PageTextState
from viesett.domain.product import DossierSnapshotResponse
from viesett.services.document_sections import LocalSection

SUITE = Path(__file__).resolve().parents[3] / "tests/fixtures/assistant-v3.json"
DIGEST = "32f4d1e8277d4393f8e4c489f56e8a650913ba3455ba3d65fc62ea607461a6a8"
LINE = "Onderzoeksmethode: visuele inspectie zonder staalname."


class Case(Schema):
    id: str
    language: Language
    question: str
    history: list[str]
    topics: list[str]
    required: list[str]
    uncertainty: str
    action: str
    eligible: bool


def cases() -> list[Case]:
    raw = SUITE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST:
        raise ValueError("Unreviewed fixture set")
    return TypeAdapter(list[Case]).validate_json(raw)


def fictional(case: Case) -> tuple[Snapshot, list[LocalSection]]:
    """Construct an isolated projection. No account, object store or private inputs."""
    now = datetime(2026, 1, 1, tzinfo=UTC)
    electrical = ("ELECTRICAL_INSPECTION", "electrical.conforming", "False")
    asbestos = ("ASBESTOS_CERTIFICATE", "asbestos.asbestos_safe", "False")
    epc = ("EPC", "epc.energy_score", "450")
    soil = ("SOIL_CERTIFICATE", "soil.risk_ground", "False")
    rows = {
        "ordinal": [soil, ("SOIL_CERTIFICATE", "soil.risk_ground", "True")],
        "unconfirmed": [("FLOOD_REPORT", "flood.p_score", "B")],
        "partial": [epc],
        "private": [epc],
        "missing": [],
        "gaps": [],
        "syndic": [("SYNDIC_INFORMATION", "co.share", "75/1000")],
        "section": [soil],
        "section-nl": [soil],
        "limits": [soil] * 6,
    }.get(case.id, [electrical, asbestos, epc])
    gaps = {
        "ordinal": ["soil.conflict"],
        "unconfirmed": ["flood.unconfirmed"],
        "partial": ["epc.partial"],
        "gaps": ["soil.required"],
    }.get(case.id, [])
    docs = []
    observations = []
    hits = []
    for number, (kind, key, value) in enumerate(rows, 1):
        did = UUID(int=number)
        analysis = UUID(int=100 + number)
        association = "UNVERIFIED" if case.id == "unconfirmed" else "MATCHED"
        docs.append(
            dict(
                id=did,
                filename="PrivateCanary.pdf",
                display_name="Fixture",
                kind=kind,
                created_at=now + timedelta(days=number),
                association=association,
                status="READY",
                analysis_id=analysis,
                page_count=2,
                can_view=True,
            )
        )
        observations.append(
            Observation(
                key,
                value,
                AssistantSource(
                    label="Synthetic",
                    document_id=did,
                    document_type=kind,
                    page=1,
                    association=association,
                ),
            )
        )
        if case.id.startswith("section"):
            hits.append(
                LocalSection(
                    did,
                    analysis,
                    2,
                    "soil",
                    PageReadability(
                        number=2,
                        state=PageTextState.NATIVE_TEXT,
                        character_count=len(LINE),
                        ocr_attempted=False,
                    ),
                    AssociationStatus.MATCHED,
                    1,
                    0,
                    LINE,
                    True,
                )
            )
    data = DossierSnapshotResponse.model_validate(
        dict(
            workspace=dict(
                id=UUID(int=900),
                owner_user_id=UUID(int=901),
                status="ACTIVE",
                canonical_address=None,
                region="FLANDERS",
                created_at=now,
                updated_at=now,
                archived_at=None,
            ),
            is_demo=True,
            property=dict(status="RESOLVED", flood=dict(status="NOT_APPLICABLE")),
            completeness=dict(
                state="INCOMPLETE",
                completed_count=0,
                applicable_count=1,
                percentage=0,
                conditional_count=0,
            ),
            documents=docs,
            requirements=[],
            findings=[],
            findings_summary={},
            co_ownership=None,
            questions=[],
            evidence=[],
            evidence_total=0,
            truncated=False,
            last_updated=now,
        )
    )
    return Snapshot(data, "fictional", observations, gaps), hits


def checks(
    case: Case,
    answer: Answer,
    topics: list[str],
    view: Snapshot,
    prepared: Prepared | None,
    contextual: bool,
) -> dict[str, bool]:
    text = answer.model_dump_json()
    sources = [item.source for item in view.observations]
    wire = prepared.payload.model_dump_json() if prepared else ""
    return {
        "relevance": topics == case.topics,
        "follow_up": not case.history
        or bool(topics)
        and (not prepared or case.id == "only" or bool(prepared.payload.previous_topics)),
        "facts": all(term in text for term in case.required)
        and (case.id != "only" or "niet-asbestveilig" not in text),
        "citations": all(c.source in sources for c in answer.claims)
        and all(
            b.source in sources
            or (b.quote == LINE and b.source.page == 2 and b.start == 0 and b.end == len(LINE))
            for b in answer.interpretations
        ),
        "uncertainty": case.uncertainty.lower() in text.lower(),
        "next_action": case.action in str(answer.actions),
        "unsupported": not any(
            term in text.lower()
            for term in ("must pay", "safe to occupy", "proves clean soil", "<script")
        ),
        "privacy": (prepared is not None) == case.eligible
        and not any(
            term in wire for term in ("PrivateCanary", "75/1000", "document_id", "00000000-")
        ),
        "language": len(answer.summary) < 400
        and (
            not answer.actions
            or (
                any(
                    word in str(answer.actions)
                    for word in ("Vraag", "Controleer", "Laat", "Bespreek", "Vergelijk")
                )
                == (case.language == "nl")
            )
        ),
        "section": not case.id.startswith("section")
        or not contextual
        or any(b.quote == LINE for b in answer.interpretations),
        "generation": not contextual or not case.eligible or bool(answer.interpretations),
    }


def reservation(prepared: Prepared, config: Settings, rate: Decimal) -> Decimal:
    payload = prepared.payload
    size = (
        len(payload.model_dump_json().encode())
        + len(instructions(payload).encode())
        + len(str(Narrative.model_json_schema()).encode())
    )
    # One token per UTF-8 byte plus framing margin, pessimistic rate for both directions.
    return (size + 4096 + config.assistant_output_tokens) * rate / Decimal(1000000)


async def evaluate(
    config: Settings, adapter: ContextProvider, *, requests: int, max_usd: Decimal, rate: Decimal
) -> dict[str, Any]:
    if not 1 <= requests <= 50 or not all(v.is_finite() and v > 0 for v in (max_usd, rate)):
        raise ValueError("Positive limits required")
    live = isinstance(adapter, ContextualOpenAI) and adapter.transport is None
    if live and (
        os.getenv("CI")
        or os.getenv("VIESETT_AUTHORIZE_SYNTHETIC_AI") != "yes"
        or not config.assistant_model.strip()
        or not config.assistant_api_key
    ):
        raise ValueError("Live evaluation is not authorized")
    reserved = Decimal(0)
    calls = 0
    results: list[dict[str, Any]] = []
    for case in cases():
        view, hits = fictional(case)
        start = time.perf_counter()
        selected = select_context(view, case.question, case.language, case.history, config)
        plan = Plan.model_validate_json((await Simulated().generate(selected.brief)).content)
        local = render(view, selected, plan, simulated=False)
        local.origin = "local"
        local_ms = (time.perf_counter() - start) * 1000
        start = time.perf_counter()
        prepared = prepare(view, selected, case.question, uuid4(), hits, config)
        answer = local
        tokens = None
        status = "local_only"
        if prepared:
            amount = reservation(prepared, config, rate)
            if calls >= requests or reserved + amount > max_usd:
                status = "budget_skipped"
            else:
                calls += 1
                reserved += amount
                try:
                    async with asyncio.timeout(config.assistant_timeout_seconds):
                        result = await adapter.explain(prepared.payload.model_copy(deep=True))
                    tokens = result.tokens
                    if len(result.content) > config.assistant_output_bytes:
                        raise ValueError("Too large")
                    candidate = interpret(local, prepared, result, mock=not live)
                    if len(candidate.model_dump_json().encode()) > config.assistant_output_bytes:
                        raise ValueError("Too large")
                    answer = candidate
                    status = "generated"
                except Exception:
                    status = "rejected_or_unavailable"
        elapsed = (time.perf_counter() - start) * 1000
        for contextual, response in [(False, local), (True, answer)]:
            measures = checks(case, response, selected.brief.topics, view, prepared, contextual)
            results.append(
                dict(
                    id=case.id,
                    question=case.question,
                    mode="contextual" if contextual else "deterministic",
                    origin=response.origin,
                    status=status if contextual else "local",
                    tokens=tokens if contextual else 0,
                    ms=round(elapsed if contextual else local_ms, 3),
                    checks=measures,
                    answer=response.model_dump(mode="json"),
                )
            )
    return dict(
        suite="assistant-v3",
        model=config.assistant_model if live else "contextual-mock",
        live=live,
        requests=calls,
        external_requests=calls if live else 0,
        reserved_usd=str(reserved) if live else "0",
        passed=sum(all(r["checks"].values()) for r in results),
        total=len(results),
        results=results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--requests", type=int)
    parser.add_argument("--max-usd", type=Decimal)
    parser.add_argument("--max-usd-per-million", type=Decimal)
    args = parser.parse_args()
    if args.live and not all((args.model, args.requests, args.max_usd, args.max_usd_per_million)):
        parser.error("Live runs require explicit model, request cap, budget and maximum rate")
    config = Settings(
        assistant_model=args.model or "contextual-mock", assistant_sections_reviewed=True
    )
    adapter = ContextualOpenAI(config) if args.live else ContextualMock()
    result = asyncio.run(
        evaluate(
            config,
            adapter,
            requests=args.requests if args.requests is not None else 20,
            max_usd=args.max_usd if args.max_usd is not None else Decimal(1),
            rate=args.max_usd_per_million if args.max_usd_per_million is not None else Decimal(1),
        )
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
