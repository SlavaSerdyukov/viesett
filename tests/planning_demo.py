"""Explicit offline app for the dedicated local-planning browser regression."""

import asyncio

from fastapi import FastAPI

from viesett.assistant.planning import Query, QueryPlan
from viesett.assistant.provider import Result
from viesett.demo import create_demo_app
from viesett.domain.base import Schema


class BrowserFixture:
    async def generate(
        self, prompt: str, payload: Schema, output: type[Schema], limit: int
    ) -> Result:
        assert isinstance(payload, Query)
        if "timeout" in payload.question:
            raise TimeoutError
        if "invalid" in payload.question:
            return Result(b'{"fact":"unverified"}')
        await asyncio.sleep(0.01)
        plan = QueryPlan(
            topics=["electrical", "epc"], intent="compare", excluded=[], follow_up=False
        )
        return Result(plan.model_dump_json().encode(), 0)


def create() -> FastAPI:
    app = create_demo_app()
    if app.state.runtime.settings.environment != "test":
        raise RuntimeError("Only isolated test workspaces")
    app.state.local_planner = BrowserFixture()
    return app
