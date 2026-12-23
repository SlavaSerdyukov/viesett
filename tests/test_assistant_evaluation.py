from decimal import Decimal
from uuid import uuid4

import pytest

from viesett.assistant.context import select_context
from viesett.assistant.narrative import ContextualMock, ContextualOpenAI, uncertain
from viesett.assistant.preparation import prepare
from viesett.core.config import Settings
from viesett.tools.evaluate_assistant import cases, evaluate, fictional


async def test_v3_paired_offline_suite(settings: Settings) -> None:
    settings.assistant_sections_reviewed = True
    report = await evaluate(
        settings, ContextualMock(), requests=20, max_usd=Decimal("1"), rate=Decimal("1")
    )
    assert report["passed"] == report["total"] == 40
    assert report["requests"] == 14 and report["external_requests"] == 0 and not report["live"]
    results = report["results"]
    assert sum(r["origin"] == "contextual_mock" for r in results) == 14
    assert all(r["tokens"] in {0, None} for r in results)
    assert all(r["ms"] >= 0 for r in results)
    assert all(
        left["answer"]["claims"] == right["answer"]["claims"]
        for left, right in zip(results[::2], results[1::2], strict=True)
    )
    assert all(len(r["answer"]["claims"]) <= 4 for r in results if r["id"] == "limits")


async def test_limits_and_explicit_authorization(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    for limit, usd, expected in [(1, "10", 1), (4, "0.000001", 0)]:
        report = await evaluate(
            settings, ContextualMock(), requests=limit, max_usd=Decimal(usd), rate=Decimal("5")
        )
        assert report["requests"] == expected
        assert any(row["status"] == "budget_skipped" for row in report["results"])
    for limit, usd in [(100, "1"), (0, "1"), (4, "NaN"), (1, "Infinity"), (5, "-1")]:
        with pytest.raises(ValueError):
            await evaluate(
                settings, ContextualMock(), requests=limit, max_usd=Decimal(usd), rate=Decimal("1")
            )
    monkeypatch.delenv("VIESETT_AUTHORIZE_SYNTHETIC_AI", raising=False)
    with pytest.raises(ValueError, match="not authorized"):
        await evaluate(
            settings,
            ContextualOpenAI(settings),
            requests=1,
            max_usd=Decimal("1"),
            rate=Decimal("1"),
        )


def test_preparation_fails_closed_over_byte_cap(settings: Settings) -> None:
    case = cases()[0]
    view, _ = fictional(case)
    selection = select_context(view, case.question, case.language, case.history, settings)
    settings.assistant_context_bytes = len(selection.brief.model_dump_json().encode())
    assert prepare(view, selection, case.question, uuid4(), [], settings) is None


@pytest.mark.parametrize(
    "text",
    [
        "This may leave the exact extent of the areas inspected unclear.",
        "This may leave the wiring is safe unclear.",
        "This may leave the wiring and a debt of 500 unclear.",
        "This may leave the wiring <img> unclear.",
        "The wiring is fully compliant.",
    ],
)
def test_valid_reference_cannot_confer_an_unsupported_predicate(text: str) -> None:
    assert not uncertain(text, "electrical", False)
