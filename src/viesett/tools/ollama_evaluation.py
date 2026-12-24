"""Loopback transport for the pinned synthetic evaluation only. Never an app provider."""

import json
import os
from typing import Any

import httpx

from viesett.assistant.narrative import Narrative, instructions
from viesett.assistant.ollama import DIGESTS, LLAMA, LocalFailure, Loopback, Ollama
from viesett.assistant.ollama import ENDPOINT as ENDPOINT
from viesett.assistant.ollama import MAX_BYTES as MAX_BYTES
from viesett.assistant.preparation import Context
from viesett.assistant.provider import Result

MODEL = LLAMA
DIGEST = DIGESTS[MODEL]


class OllamaEvaluation(Loopback):
    def __init__(self, *, transport: httpx.MockTransport | None = None) -> None:
        super().__init__(MODEL, transport)
        self._output_limit: int | None = None

    def authorize(self) -> None:
        if self.transport is None and (
            os.getenv("CI")
            or os.getenv("VIESETT_ENVIRONMENT") != "test"
            or os.getenv("VIESETT_AUTHORIZE_LOCAL_EVAL") != "yes"
        ):
            raise ValueError("Local evaluation is not authorized")

    async def _request(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        self.authorize()
        return await super()._request(path, body)

    async def verify(self, *, output_limit: int = 512) -> None:
        """Check the installed tag without pulling, loading or generating."""
        self._output_limit = None
        if output_limit <= 0:
            raise ValueError("Positive output limit required")
        self.authorize()
        if self.transport is None:
            await Ollama(MODEL).verify()
        models = (await self._request("/api/tags")).get("models")
        if not isinstance(models, list):
            raise LocalFailure("model_inventory")
        matches = [m for m in models if isinstance(m, dict) and m.get("name") == MODEL]
        if (
            len(matches) != 1
            or matches[0].get("digest") != DIGEST
            or matches[0].get("remote_host")
            or matches[0].get("remote_model")
        ):
            raise ValueError("Pinned local model unavailable")
        self._output_limit = min(512, output_limit)

    async def explain(self, context: Context) -> Result:
        self.metrics = {}
        if self._output_limit is None:
            raise ValueError("Verify the local model before generation")
        schema = Narrative.model_json_schema()
        prompt = (
            instructions(context)
            + "\nReturn JSON matching "
            + json.dumps(schema, separators=(",", ":"))
        )
        envelope = await self._request(
            "/api/chat",
            {
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": context.model_dump_json()},
                ],
                "format": schema,
                "stream": False,
                "options": {
                    "num_ctx": 8192,
                    "num_predict": self._output_limit,
                    "temperature": 0,
                    "seed": 92,
                },
                "keep_alive": "5m",
            },
        )
        return self._parse(envelope)
