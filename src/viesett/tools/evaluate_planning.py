"""M9.3 paired local benchmark. Offline by default. Only pinned fictional cases."""

import argparse
import asyncio
import hashlib
import json
import os
import time
from collections import Counter
from typing import Any
from uuid import UUID

import httpx
from pydantic import TypeAdapter, ValidationError

from viesett.assistant.answers import render
from viesett.assistant.context import SENSITIVE, Selection, Snapshot, select_context
from viesett.assistant.contracts import Answer, Language
from viesett.assistant.excerpts import extract
from viesett.assistant.narrative import Narrative, instructions, interpret
from viesett.assistant.ollama import DIGESTS, LocalFailure, Ollama
from viesett.assistant.planning import PROMPT, QueryPlan, minimize, resolve, route, sensitive
from viesett.assistant.preparation import prepare
from viesett.assistant.provider import ProviderFailure, local_plan
from viesett.core.config import Settings
from viesett.domain.base import Schema
from viesett.tools.evaluate_assistant import SUITE, Case, cases, fictional, rejected

FRESH = SUITE.with_name("assistant-m93-heldout.json")
DIGEST = "cfa7cec8020bfe411574946c033e3aeaa0cb6aef357f3bdfaa3d7baa9e5ca033"
RUBRIC = SUITE.parents[2] / "docs/assistant-m93-rubric.md"
RUBRIC_DIGEST = "01bcff70391882975802805fbd92962c73cdc816de6136f4dd3962ee79926703"


class Target(Schema):
    id: str
    language: Language
    question: str
    fixture: str
    history: list[str]
    topics: list[str]
    intent: str
    fields: list[str]
    gaps: list[str]


def dataset() -> list[tuple[str, Case, Target | None]]:
    raw = FRESH.read_bytes()
    if (
        hashlib.sha256(raw).hexdigest() != DIGEST
        or hashlib.sha256(RUBRIC.read_bytes()).hexdigest() != RUBRIC_DIGEST
    ):
        raise ValueError("Unreviewed benchmark or rubric")
    rows: list[tuple[str, Case, Target | None]] = [
        (name, c, None)
        for name, held in (("v3", False), ("m92", True))
        for c in cases(held_out=held)
    ]
    templates = {c.id: c for _, c, _ in rows}
    for t in TypeAdapter(list[Target]).validate_json(raw):
        case = templates[t.fixture].model_copy(
            update={
                "language": t.language,
                "question": t.question,
                "history": t.history,
                "topics": t.topics,
            }
        )
        rows.append(("m93", case, t))
    return rows


def path_metrics(
    selection: Selection, answer: Answer, case: Case, target: Target | None
) -> dict[str, Any]:
    brief = selection.brief
    fields = [f.field for f in brief.observations]
    return dict(
        intent=brief.intent,
        topics=brief.topics,
        fields=fields,
        gaps=brief.gaps,
        topics_correct=set(brief.topics) == set(case.topics),
        intent_correct=brief.intent == target.intent if target else None,
        relevant=Counter(fields) == Counter(target.fields) if target else None,
        qualifications=set(target.gaps) <= set(brief.gaps) if target else None,
        references=len(answer.claims) == len(fields)
        and all(
            c.source == selection.sources[f.ref] and c.authority == f.authority
            for c, f in zip(answer.claims, brief.observations, strict=True)
        ),
        answer=answer.model_dump(mode="json"),
    )


def failure(exc: Exception) -> str:
    if isinstance(exc, LocalFailure):
        return exc.reason
    if isinstance(exc, (TimeoutError, httpx.TimeoutException)):
        return "timeout"
    if isinstance(exc, ValidationError):
        return "schema"
    if isinstance(exc, ProviderFailure):
        return "semantic"
    return "unavailable"


async def benchmark(engine: Ollama | None = None, *, cap: int = 96) -> dict[str, Any]:
    live = engine is not None and engine.transport is None
    if live and (
        os.getenv("CI")
        or os.getenv("VIESETT_ENVIRONMENT") != "test"
        or os.getenv("VIESETT_AUTHORIZE_M93") != "yes"
    ):
        raise ValueError("Live local planning evaluation is not authorized")
    if not 1 <= cap <= 96:
        raise ValueError("Invalid request cap")
    settings = Settings(
        environment="test",
        assistant_sections_reviewed=True,
        assistant_local_reviewed=True,
        assistant_retention_reviewed=True,
        assistant_provider="ollama",
        assistant_context_bytes=6000,
        assistant_output_tokens=512,
        assistant_output_bytes=8192,
        assistant_history_limit=3,
        assistant_evidence_limit=12,
    )
    rows = dataset()
    if engine:
        async with asyncio.timeout(15):
            await engine.verify()
    results = []
    attempts = sent = 0
    for suite, case, target in rows:
        view, hits = fictional(case)
        row: dict[str, Any] = {
            "suite": suite,
            "id": target.id if target else case.id,
            "language": case.language,
            "question": case.question,
        }
        results.append(row)
        if sensitive(case.question):
            del row["question"]
            row.update(
                status="privacy_refusal", expected=bool(target and target.intent == "reject")
            )
            continue

        def display(s: Selection, view: Snapshot = view) -> Answer:
            answer = render(view, s, local_plan(s.brief), simulated=False)
            answer.origin = "local"
            return answer

        start = time.perf_counter()
        if SENSITIVE.search(case.question):
            row["a"] = {"status": "privacy_refusal"}
        else:
            a = select_context(view, case.question, case.language, case.history, settings)
            row["a"] = path_metrics(a, display(a), case, target)
        row["a_ms"] = round((time.perf_counter() - start) * 1000, 3)
        routing = route(view, case.question, case.language, case.history, settings)
        selected = routing.selection
        control = extract(display(selected), view, selected, hits)
        row["control"] = path_metrics(selected, control, case, target)
        row["plan"] = "offline" if routing.query else "bypass"
        if engine and routing.query and attempts < cap:
            attempts += 1
            start = time.perf_counter()
            try:
                result = await engine.generate(PROMPT, routing.query, QueryPlan, 192)
                candidate = QueryPlan.model_validate_json(result.content, strict=True)
                row["proposal"] = candidate.model_dump()
                selected = resolve(view, routing, result, settings)
                row["plan"] = "accepted"
            except (
                TimeoutError,
                httpx.HTTPError,
                ProviderFailure,
                ValueError,
                RecursionError,
            ) as exc:
                row["plan"] = failure(exc)
            row["plan_ms"] = round((time.perf_counter() - start) * 1000, 3)
            row["plan_metrics"] = engine.metrics.copy()
            sent += engine.metrics.get("attempted", 0)
        elif engine and routing.query:
            row["plan"] = "budget"
        b = extract(display(selected), view, selected, hits)
        row["b"] = path_metrics(selected, b, case, target)
        row["b_changed"] = b != control
        row["c"] = "offline" if not engine else "ineligible"
        # Keep synthetic citation handles identical across paired model runs.
        # Live conversations continue to use their own random nonce.
        prepared = (
            prepare(view, selected, case.question, UUID(int=len(results)), hits, settings)
            if minimize(case.question)
            else None
        )
        if engine and prepared and attempts < cap:
            attempts += 1
            start = time.perf_counter()
            proposal = None
            try:
                payload = prepared.payload
                proposal = await engine.generate(instructions(payload), payload, Narrative, 512)
                if len(proposal.content) > settings.assistant_output_bytes:
                    raise LocalFailure("size")
                row["untrusted_explanation"] = proposal.content.decode()
                c = interpret(b, prepared, proposal, mock=not live)
                if len(c.model_dump_json().encode()) > settings.assistant_output_bytes:
                    raise LocalFailure("size")
                row["c"] = "accepted"
                row["c_answer"] = c.model_dump(mode="json")
            except (
                TimeoutError,
                httpx.HTTPError,
                ProviderFailure,
                ValueError,
                RecursionError,
            ) as exc:
                row["c"] = failure(exc)
                if type(exc) is ProviderFailure and proposal:
                    row["errors"] = rejected(prepared, proposal)
            row["c_ms"] = round((time.perf_counter() - start) * 1000, 3)
            row["c_metrics"] = engine.metrics.copy()
            sent += engine.metrics.get("attempted", 0)
        elif engine and prepared:
            row["c"] = "budget"
    return dict(
        live=live,
        provider=("ollama" if live else "mock" if engine else "offline"),
        model=engine.model if live and engine else None,
        digest=DIGESTS[engine.model] if live and engine else None,
        attempts=attempts,
        requests=sent if live else 0,
        external_requests=0,
        results=results,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=list(DIGESTS))
    parser.add_argument("--requests", type=int)
    args = parser.parse_args()
    if bool(args.model) != (args.requests is not None):
        parser.error("Use a pinned model and explicit cap together")
    print(
        json.dumps(
            asyncio.run(
                benchmark(
                    Ollama(args.model) if args.model else None,
                    cap=args.requests if args.requests is not None else 96,
                )
            ),
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
