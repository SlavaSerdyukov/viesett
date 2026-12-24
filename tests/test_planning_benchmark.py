"""Controls for the paired benchmark. Never perform inference in pytest."""

import json
from collections import Counter

import httpx
import pytest

from viesett.assistant.narrative import ContextualMock
from viesett.assistant.ollama import DIGESTS, LLAMA, Ollama
from viesett.assistant.planning import QueryPlan
from viesett.assistant.preparation import Context
from viesett.tools.evaluate_planning import benchmark, dataset


async def test_default_does_not_generate_or_expose_blocked_input() -> None:
    rows = dataset()
    assert Counter(entry[0] for entry in rows) == {"v3": 20, "m92": 12, "m93": 16}
    assert len({c.question for suite, c, _ in rows if suite == "m93"}) == 16
    assert not {c.question for suite, c, _ in rows if suite == "m93"} & {
        c.question for suite, c, _ in rows if suite != "m93"
    }
    report = await benchmark()
    assert not report["live"] and report["requests"] == report["attempts"] == 0
    assert "fictional-demo-123" not in str(report)
    for row in report["results"]:
        if row.get("status") == "privacy_refusal":
            assert row["expected"]
        else:
            assert row["b"] == row["control"]
            assert row["b"]["references"]


async def test_approval_and_budget_required(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("VIESETT_AUTHORIZE_M93", raising=False)
    with pytest.raises(ValueError, match="not authorized"):
        await benchmark(Ollama(LLAMA))
    monkeypatch.setenv("VIESETT_AUTHORIZE_M93", "yes")
    monkeypatch.setenv("CI", "1")
    with pytest.raises(ValueError, match="not authorized"):
        await benchmark(Ollama(LLAMA))
    with pytest.raises(ValueError, match="cap"):
        await benchmark(cap=97)


@pytest.mark.parametrize("broken", [False, True])
async def test_paired_protocol_keeps_mocks_distinct_and_fallback_stable(broken: bool) -> None:
    sent = []

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/status":
            return httpx.Response(200, json={"cloud": {"disabled": True}})
        if request.url.path == "/api/tags":
            return httpx.Response(
                200,
                json={
                    "models": [
                        {
                            "name": LLAMA,
                            "digest": DIGESTS[LLAMA],
                            "details": {"quantization_level": "Q4_K_M"},
                        }
                    ]
                },
            )
        body = json.loads(request.content)
        user = body["messages"][1]["content"]
        assert "PrivateCanary" not in user and "Robin" not in user and "fictional-demo" not in user
        sent.append(user)
        if body["format"] == QueryPlan.model_json_schema():
            text = json.dumps(
                {"topics": ["soil"], "intent": "method", "excluded": [], "follow_up": False}
            )
            if broken:
                text = '{"findings": []}'
        else:
            context = Context.model_validate_json(user)
            candidate = json.loads((await ContextualMock().explain(context)).content)
            if broken:
                candidate["direct"]["ref"] = "unknown"
            text = json.dumps(candidate)
        return httpx.Response(
            200,
            json={
                "model": LLAMA,
                "done": True,
                "done_reason": "stop",
                "message": {"role": "assistant", "content": text},
            },
        )

    engine = Ollama(LLAMA, httpx.MockTransport(handler))
    result = await benchmark(engine)
    assert result["provider"] == "mock" and not result["live"]
    assert result["requests"] == result["external_requests"] == 0
    assert result["attempts"] == len(sent)
    assert all(r.get("c") != "accepted" or r["c_answer"]["simulated"] for r in result["results"])
    if broken:
        assert any("unknown_ref" in r.get("errors", []) for r in result["results"])
        assert all(not r.get("b_changed") for r in result["results"])
    else:
        assert any(r.get("c") == "accepted" for r in result["results"])
    first_pass = sent.copy()
    sent.clear()
    await benchmark(engine)
    assert sent == first_pass
    sent.clear()
    capped = await benchmark(engine, cap=1)
    assert capped["attempts"] == len(sent) == 1
    assert any(r.get("plan") == "budget" for r in capped["results"])
