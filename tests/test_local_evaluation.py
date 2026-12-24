"""M9.2 regression tests. All local generation requests use MockTransport."""

import json
import sys
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from tests.helpers import attest
from tests.test_assistant import chat as chat
from viesett.assistant.narrative import ContextualMock, ContextualOpenAI, Narrative
from viesett.assistant.preparation import Context
from viesett.core.config import Settings
from viesett.tools import evaluate_assistant as runner
from viesett.tools.ollama_evaluation import (
    DIGEST,
    ENDPOINT,
    MAX_BYTES,
    MODEL,
    OllamaEvaluation,
)


class LocalStub:
    def __init__(self, fault: str = "") -> None:
        self.fault = fault
        self.calls: list[Context] = []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        assert str(request.url).startswith(ENDPOINT + "/api/")
        assert "authorization" not in request.headers
        assert request.headers["accept-encoding"] == "identity"
        if request.url.path == "/api/tags":
            assert request.method == "GET"
            tag = {"name": MODEL, "digest": DIGEST}
            if self.fault == "digest":
                tag["digest"] = "moved"
            if self.fault == "remote":
                tag["remote_host"] = "https://example.invalid"
            return httpx.Response(200, json={"models": [tag]})
        assert request.method == "POST" and request.url.path == "/api/chat"
        body = json.loads(request.content)
        assert body["model"] == MODEL and body["stream"] is False
        assert body["format"] == Narrative.model_json_schema()
        assert body["options"]["num_predict"] == 512
        assert body["options"]["temperature"] == 0
        assert "PrivateCanary" not in request.content.decode()
        context = Context.model_validate_json(body["messages"][1]["content"])
        self.calls.append(context)
        result = await ContextualMock().explain(context)
        candidate = Narrative.model_validate_json(result.content)
        if self.fault == "ref":
            candidate.direct.ref = "invented"
        if self.fault == "controls":
            candidate.next_action = "pay"
            candidate.limitations.append("invented")
            candidate.clarification = "unexpected"
            candidate.direct.quote = "invented"
            candidate.supporting = [candidate.direct]
        if self.fault == "text":
            candidate.direct.explanation = "The property is safe."
        if self.fault == "timeout":
            raise TimeoutError
        if self.fault == "redirect":
            return httpx.Response(302, headers={"location": "https://example.invalid"})
        if self.fault == "excess":
            return httpx.Response(200, content=b"x" * (MAX_BYTES + 1))
        if self.fault == "malformed":
            return httpx.Response(200, content=b"not json")
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "done": True,
                "done_reason": "length" if self.fault == "truncated" else "stop",
                "message": {
                    "role": "assistant",
                    "tool_calls": ["invalid"] if self.fault == "tools" else [],
                    "content": "{}" if self.fault == "schema" else candidate.model_dump_json(),
                },
                "prompt_eval_count": 700,
                "eval_count": 101,
                "total_duration": 1024,
            },
        )


async def paired(
    settings: Settings, stub: LocalStub, *, n: int = 1, inspect: bool = False, held: bool = False
) -> dict[str, Any]:
    settings.assistant_sections_reviewed = True
    return await runner.evaluate(
        settings,
        OllamaEvaluation(transport=httpx.MockTransport(stub)),
        requests=n,
        max_usd=Decimal("1"),
        rate=Decimal("1"),
        inspect_local=inspect,
        held_out=held,
    )


async def test_offline_transport_preserves_accepted_claims_and_request_cap(
    settings: Settings,
) -> None:
    stub = LocalStub()
    report = await paired(settings, stub, n=2)
    assert report["requests"] == len(stub.calls) == 2
    assert not report["live"] and report["model"] == "contextual-mock"
    assert report["local_model_requests"] == report["external_requests"] == 0
    assert report["reserved_usd"] == "0"
    left, right = report["results"][:2]
    assert right["answer"]["claims"] == left["answer"]["claims"]
    assert right["origin"] == "contextual_mock"
    assert right["tokens"] == 801
    assert right["ollama"]["total_duration"] == 1024
    assert "untrusted_candidate" not in right and "synthetic_context" not in right
    assert report["results"][5]["status"] == "budget_skipped"


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        ("ref", "unknown_ref"),
        ("controls", "duplicate_ref"),
        ("text", "explanation"),
        ("timeout", "timeout"),
        ("redirect", "transport"),
        ("excess", "envelope_size"),
        ("malformed", "envelope"),
        ("truncated", "incomplete"),
        ("tools", "envelope"),
        ("schema", "schema"),
    ],
)
async def test_offline_rejections_retain_local_answer(
    settings: Settings, fault: str, reason: str
) -> None:
    stub = LocalStub(fault)
    report = await paired(settings, stub, inspect=True)
    left, right = report["results"][:2]
    assert len(stub.calls) == 1
    assert right["answer"] == left["answer"]
    assert right["status"] == "rejected_or_unavailable" and reason in right["failures"]
    if fault == "controls":
        assert set(right["failures"]) == {
            "duplicate_ref",
            "quote",
            "limitations",
            "action",
            "clarification",
        }
    if fault == "text":
        assert "property is safe" in right["untrusted_candidate"]
        assert "property is safe" not in str(right["answer"])


@pytest.mark.parametrize("fault", ["remote", "digest"])
async def test_rejects_moved_or_cloud_tag_before_generation(settings: Settings, fault: str) -> None:
    stub = LocalStub(fault)
    with pytest.raises(ValueError, match="Pinned"):
        await paired(settings, stub)
    assert not stub.calls


async def test_explicit_local_opt_in_and_ci_denial(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIESETT_AUTHORIZE_LOCAL_EVAL", raising=False)
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.setenv("VIESETT_ENVIRONMENT", "test")
    adapter = OllamaEvaluation()
    with pytest.raises(ValueError, match="not authorized"):
        await adapter.verify()
    monkeypatch.setenv("VIESETT_AUTHORIZE_LOCAL_EVAL", "yes")
    monkeypatch.setenv("CI", "true")
    with pytest.raises(ValueError, match="not authorized"):
        await adapter.verify()
    monkeypatch.delenv("CI")
    monkeypatch.setenv("VIESETT_ENVIRONMENT", "production")
    with pytest.raises(ValueError, match="not authorized"):
        await adapter.verify()


async def test_verified_model_required_before_chat(settings: Settings) -> None:
    stub = LocalStub()
    await paired(settings, stub)
    adapter = OllamaEvaluation(transport=httpx.MockTransport(stub))
    with pytest.raises(ValueError, match="Verify"):
        await adapter.explain(stub.calls[0])
    assert len(stub.calls) == 1


async def test_held_out_is_pinned_and_never_uses_external_adapter(settings: Settings) -> None:
    suite = runner.cases(held_out=True)
    assert len(suite) == len({case.id for case in suite}) == 12
    assert sum(case.language == "nl" for case in suite) == 6
    assert not {c.question for c in suite} & {c.question for c in runner.cases()}
    with pytest.raises(ValueError, match="Invalid evaluation mode"):
        await runner.evaluate(
            settings,
            ContextualOpenAI(settings),
            requests=1,
            rate=Decimal(1),
            max_usd=Decimal(1),
            held_out=True,
        )
    stub = LocalStub()
    report = await paired(settings, stub, n=12, held=True)
    assert report["total"] == 24 and not report["live"]
    by_id = {row["id"]: row for row in report["results"][1::2]}
    assert all(row["checks"]["privacy"] for row in by_id.values())
    assert not by_id["epc-number"]["checks"]["preview_target"]
    assert not by_id["private-name"]["preview"]
    assert not by_id["unclear"]["preview"]
    assert "Robin" not in str(stub.calls)
    assert "21000" in str(by_id["reserve-amount"]["answer"])
    assert "2025-05-16" in str(by_id["dated-soil"]["answer"])


@pytest.mark.parametrize(
    "args",
    [
        ["--ollama"],
        ["--ollama", "--requests", "51"],
        ["--ollama", "--live"],
        ["--inspect-local"],
        ["--ollama", "--requests", "5", "--model", "other"],
        ["--live", "--held-out"],
    ],
)
def test_local_cli_refuses_unsafe_combinations(
    monkeypatch: pytest.MonkeyPatch, args: list[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["evaluate_assistant", *args])
    with pytest.raises(SystemExit) as exc:
        runner.main()
    assert exc.value.code == 2


async def test_local_evaluation_does_not_activate_app(chat: SimpleNamespace) -> None:
    await attest(chat.client)
    demo = await chat.client.post("/api/v1/development/demo-dossier")
    assert demo.status_code == 201
    root = "/api/v1/workspaces/" + demo.json()["workspace"]["id"] + "/assistant"
    chat.settings.assistant_provider = "contextual"
    chat.settings.assistant_model = MODEL
    chat.settings.assistant_api_key = None
    home = (await chat.client.get(root)).json()
    assert home["mode"] == "deterministic"
    url = root + "/conversations"
    path = url + "/" + (await chat.client.post(url, json={})).json()["id"]
    question = {"question": "What should I check about the wiring?"}
    assert (await chat.client.post(path + "/preview", json=question)).status_code == 409
    for payload in (question, {"question": "Why?"}):
        message = await chat.client.post(path + "/messages", json=payload)
        assert message.status_code == 200
        answer = message.json()["turns"][-1]["answer"]
        assert answer["origin"] == "local" and "non-compliance" in str(answer)
    assert len((await chat.client.get(path)).json()["turns"]) == 2
