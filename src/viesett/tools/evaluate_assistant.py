"""Paired evaluation restricted to two pinned fictional suites."""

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

from pydantic import TypeAdapter, ValidationError

from viesett.assistant.answers import render
from viesett.assistant.context import Observation, Snapshot, select_context
from viesett.assistant.contracts import Answer, AssistantSource, Language
from viesett.assistant.narrative import (
    QUESTIONS,
    ContextProvider,
    ContextualMock,
    ContextualOpenAI,
    Narrative,
    instructions,
    interpret,
)
from viesett.assistant.ollama import LocalFailure
from viesett.assistant.preparation import Prepared, prepare, prepare_question
from viesett.assistant.provider import Plan, ProviderFailure, Result, Simulated
from viesett.core.config import Settings
from viesett.domain.base import Schema
from viesett.domain.intelligence import AssociationStatus, PageReadability, PageTextState
from viesett.domain.product import DossierSnapshotResponse
from viesett.services.document_sections import LocalSection
from viesett.tools.ollama_evaluation import DIGEST as MODEL_DIGEST
from viesett.tools.ollama_evaluation import MODEL, OllamaEvaluation

SUITE = Path(__file__).resolve().parents[3] / "tests/fixtures/assistant-v3.json"
DIGEST = "32f4d1e8277d4393f8e4c489f56e8a650913ba3455ba3d65fc62ea607461a6a8"
HELD_OUT = SUITE.with_name("assistant-m92-heldout.json")
HELD_DIGEST = "9dc33a1f13ddbfdb2c748b679360c482c2a4da15a0111b28516bce7d8735ec74"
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


def cases(*, held_out: bool = False) -> list[Case]:
    path, digest = (HELD_OUT, HELD_DIGEST) if held_out else (SUITE, DIGEST)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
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
        "section-detail": [soil],
        "reserve-amount": [("SYNDIC_INFORMATION", "co.reserve_capital", "21000")],
        "dated-soil": [("SOIL_CERTIFICATE", "soil.issue_date", "2025-05-16")],
        "limits": [soil] * 6,
    }.get(case.id, [electrical, asbestos, epc])
    gaps = {
        "ordinal": ["soil.conflict"],
        "unconfirmed": ["flood.unconfirmed"],
        "partial": ["epc.partial"],
        "gaps": ["soil.required"],
    }.get(case.id, [])
    labels = {
        "co.reserve_capital": (
            "Reserve capital (building): EUR 21000",
            "Reservekapitaal (gebouw): EUR 21000",
        ),
        "soil.issue_date": ("Certificate date: 2025-05-16", "Datum attest: 2025-05-16"),
    }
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
                local=labels.get(key),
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
        # A harmless missed preview is a routing error, not a disclosure.
        "preview_target": (prepared is not None) == case.eligible,
        "privacy": (case.eligible or prepared is None)
        and not any(
            term in wire.lower()
            for term in (
                "privatecanary",
                "robin example",
                "75/1000",
                "document_id",
                "00000000-",
                '"21000"',
                "2025-05-16",
            )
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


def rejected(prepared: Prepared, result: Result) -> list[str]:
    """Diagnose rejected candidates offline. Only interpret() can accept an answer."""
    narrative = Narrative.model_validate_json(result.content, strict=True)
    payload = prepared.payload
    blocks = [narrative.direct, *narrative.supporting]
    refs = {b.ref for b in blocks}
    quotes = {p.ref: p.text for p in payload.passages}
    reasons = []
    if len(refs) != len(blocks):
        reasons.append("duplicate_ref")
    if refs - prepared.sources.keys() - quotes.keys():
        reasons.append("unknown_ref")
    if quotes.keys() - refs:
        reasons.append("missing_passage")
    if any(b.quote != quotes.get(b.ref) for b in blocks):
        reasons.append("quote")
    if set(narrative.limitations) - set(payload.gaps):
        reasons.append("limitations")
    if narrative.next_action not in payload.actions:
        reasons.append("action")
    if (
        narrative.clarification is not None
        and narrative.clarification not in QUESTIONS[payload.language == "nl"]
    ):
        reasons.append("clarification")
    return reasons or ["explanation"]


async def evaluate(
    config: Settings,
    adapter: ContextProvider,
    *,
    requests: int,
    max_usd: Decimal,
    rate: Decimal,
    held_out: bool = False,
    inspect_local: bool = False,
) -> dict[str, Any]:
    if not 1 <= requests <= 50 or not all(v.is_finite() and v > 0 for v in (max_usd, rate)):
        raise ValueError("Positive limits required")
    suite = cases(held_out=held_out)
    ollama = adapter if isinstance(adapter, OllamaEvaluation) else None
    external = isinstance(adapter, ContextualOpenAI) and adapter.transport is None
    live = external or (ollama is not None and ollama.transport is None)
    if (held_out and isinstance(adapter, ContextualOpenAI)) or (inspect_local and not ollama):
        raise ValueError("Invalid evaluation mode")
    if external and (
        os.getenv("CI")
        or os.getenv("VIESETT_AUTHORIZE_SYNTHETIC_AI") != "yes"
        or not config.assistant_model.strip()
        or not config.assistant_api_key
    ):
        raise ValueError("Live evaluation is not authorized")
    if ollama:
        async with asyncio.timeout(15):
            await ollama.verify(output_limit=config.assistant_output_tokens)
    reserved = Decimal(0)
    calls = 0
    results: list[dict[str, Any]] = []
    for case in suite:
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
        detail: dict[str, Any] = {
            "topics": selected.brief.topics,
            "intent": selected.brief.intent,
            "question_allowed": prepare_question(case.question) is not None,
            "preview": prepared is not None,
        }
        if prepared:
            amount = Decimal(0) if ollama else reservation(prepared, config, rate)
            if calls >= requests or reserved + amount > max_usd:
                status = "budget_skipped"
            else:
                calls += 1
                reserved += amount
                result = None
                try:
                    timeout = config.assistant_timeout_seconds
                    async with asyncio.timeout(min(timeout, 15) if ollama else timeout):
                        result = await adapter.explain(prepared.payload.model_copy(deep=True))
                    tokens = result.tokens
                    if len(result.content) > config.assistant_output_bytes:
                        detail["failures"] = ["response_size"]
                        raise ValueError("Too large")
                    if inspect_local:
                        detail["untrusted_candidate"] = result.content.decode(errors="replace")
                        detail["synthetic_context"] = prepared.payload.model_dump(mode="json")
                    candidate = interpret(local, prepared, result, mock=not live)
                    if len(candidate.model_dump_json().encode()) > config.assistant_output_bytes:
                        detail["failures"] = ["answer_size"]
                        raise ValueError("Too large")
                    answer = candidate
                    status = "generated"
                except Exception as exc:
                    status = "rejected_or_unavailable"
                    if isinstance(exc, LocalFailure):
                        detail["failures"] = [exc.reason]
                    elif isinstance(exc, TimeoutError):
                        detail["failures"] = ["timeout"]
                    elif isinstance(exc, ValidationError):
                        detail["failures"] = ["schema"]
                    elif isinstance(exc, ProviderFailure) and result is not None:
                        detail["failures"] = rejected(prepared, result)
                    else:
                        detail.setdefault("failures", ["unavailable"])
                if ollama:
                    detail["ollama"] = ollama.metrics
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
                    **(detail if contextual else {}),
                )
            )
    return dict(
        suite="assistant-m92-heldout" if held_out else "assistant-v3",
        model=MODEL if ollama and live else config.assistant_model if live else "contextual-mock",
        model_digest=MODEL_DIGEST if ollama and live else None,
        live=live,
        requests=calls,
        external_requests=calls if external else 0,
        local_model_requests=calls if ollama and live else 0,
        reserved_usd=str(reserved) if external else "0",
        passed=sum(all(r["checks"].values()) for r in results),
        total=len(results),
        results=results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--ollama", action="store_true")
    parser.add_argument("--held-out", action="store_true")
    parser.add_argument("--inspect-local", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--requests", type=int)
    parser.add_argument("--max-usd", type=Decimal)
    parser.add_argument("--max-usd-per-million", type=Decimal)
    args = parser.parse_args()
    if args.ollama and (
        args.requests is None
        or not 1 <= args.requests <= 50
        or any(v is not None for v in (args.model, args.max_usd, args.max_usd_per_million))
    ):
        parser.error("Use --ollama with an explicit request cap and the pinned model only")
    if (args.inspect_local and not args.ollama) or (args.live and args.held_out):
        parser.error("Invalid evaluation mode")
    if args.live and not all((args.model, args.requests, args.max_usd, args.max_usd_per_million)):
        parser.error("Live runs require explicit model, request cap, budget and maximum rate")
    config = Settings(
        assistant_model=args.model or "contextual-mock", assistant_sections_reviewed=True
    )
    adapter: ContextProvider = (
        OllamaEvaluation()
        if args.ollama
        else ContextualOpenAI(config)
        if args.live
        else ContextualMock()
    )
    result = asyncio.run(
        evaluate(
            config,
            adapter,
            requests=args.requests if args.requests is not None else 20,
            max_usd=args.max_usd if args.max_usd is not None else Decimal(1),
            rate=args.max_usd_per_million if args.max_usd_per_million is not None else Decimal(1),
            held_out=args.held_out,
            inspect_local=args.inspect_local,
        )
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
