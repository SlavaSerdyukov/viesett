"""Pinned local runtimes. No provider discovery, model pulls, tools or network fallback."""

import asyncio
import json
from typing import Any

import httpx

from viesett.assistant.provider import ProviderFailure, Result
from viesett.core.config import LocalModel as Model
from viesett.domain.base import Schema

ENDPOINT = "http://127.0.0.1:11592"
MAX_BYTES = 65536
LLAMA: Model = "llama3.1:8b-instruct-q4_K_M"
QWEN: Model = "qwen3:8b-q4_K_M"
DIGESTS = {
    LLAMA: "46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e",
    QWEN: "500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41",
}
# Single-worker profile. Reject contention rather than queueing behind a generation.
_BUSY = asyncio.Lock()


class LocalFailure(ProviderFailure):
    def __init__(self, reason: str) -> None:
        super().__init__()
        self.reason = reason


class Loopback:
    def __init__(self, model: Model, transport: httpx.MockTransport | None = None) -> None:
        if model not in DIGESTS:
            raise ValueError("Unreviewed local model")
        self.model = model
        self.transport = transport
        self.metrics: dict[str, int] = {}

    async def _request(self, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        if body is not None and len(json.dumps(body).encode()) > MAX_BYTES:
            raise LocalFailure("request_size")
        async with (
            httpx.AsyncClient(
                transport=self.transport,
                follow_redirects=False,
                trust_env=False,
                timeout=15,
                headers={"Accept-Encoding": "identity"},
            ) as client,
            client.stream("GET" if body is None else "POST", ENDPOINT + path, json=body) as reply,
        ):
            if (
                reply.status_code != 200
                or reply.headers.get("content-encoding", "identity") != "identity"
            ):
                raise LocalFailure("transport")
            data = bytearray()
            async for chunk in reply.aiter_bytes():
                if len(data) + len(chunk) > MAX_BYTES:
                    raise LocalFailure("envelope_size")
                data.extend(chunk)
        try:
            value = json.loads(data)
        except (ValueError, RecursionError):
            raise LocalFailure("envelope") from None
        if not isinstance(value, dict):
            raise LocalFailure("envelope")
        return value

    def _parse(self, envelope: dict[str, Any]) -> Result:
        message = envelope.get("message")
        if (
            envelope.get("model") != self.model
            or envelope.get("done") is not True
            or "error" in envelope
            or not isinstance(message, dict)
            or message.get("role") != "assistant"
            or message.get("tool_calls")
            or not isinstance(message.get("content"), str)
        ):
            raise LocalFailure("envelope")
        for key in (
            "prompt_eval_count",
            "eval_count",
            "load_duration",
            "total_duration",
            "prompt_eval_duration",
            "eval_duration",
        ):
            value = envelope.get(key)
            if type(value) is int and value >= 0:
                self.metrics[key] = value
        if envelope.get("done_reason") != "stop":
            raise LocalFailure("incomplete")
        tokens = None
        if {"prompt_eval_count", "eval_count"} <= self.metrics.keys():
            tokens = self.metrics["prompt_eval_count"] + self.metrics["eval_count"]
        return Result(message["content"].encode(), tokens)


class Ollama(Loopback):
    """Check the dedicated daemon immediately before each bounded generation."""

    async def verify(self) -> None:
        cloud = (await self._request("/api/status")).get("cloud")
        if not isinstance(cloud, dict) or cloud.get("disabled") is not True:
            raise LocalFailure("cloud_status")
        tags = (await self._request("/api/tags")).get("models")
        if not isinstance(tags, list):
            raise LocalFailure("inventory")
        matches = [m for m in tags if isinstance(m, dict) and m.get("name") == self.model]
        if len(matches) != 1:
            raise LocalFailure("model_missing")
        tag = matches[0]
        details = tag.get("details")
        if (
            tag.get("digest") != DIGESTS[self.model]
            or tag.get("remote_host")
            or tag.get("remote_model")
            or not isinstance(details, dict)
            or details.get("quantization_level") != "Q4_K_M"
        ):
            raise LocalFailure("identity")

    async def generate(
        self, prompt: str, payload: Schema, output: type[Schema], limit: int
    ) -> Result:
        self.metrics = {}
        if _BUSY.locked():
            raise LocalFailure("busy")
        async with _BUSY, asyncio.timeout(15):
            await self.verify()
            schema = output.model_json_schema()
            messages = [
                {
                    "role": "system",
                    "content": prompt
                    + "\nReturn only JSON matching "
                    + json.dumps(schema, separators=(",", ":")),
                },
                {"role": "user", "content": payload.model_dump_json()},
            ]
            body: dict[str, Any] = {
                "model": self.model,
                "stream": False,
                "messages": messages,
                "format": schema,
                "options": {
                    "temperature": 0,
                    "seed": 93,
                    "num_ctx": 8192,
                    "num_predict": min(limit, 512),
                },
                "keep_alive": "5m",
            }
            if self.model == QWEN:
                body["think"] = False
            self.metrics["attempted"] = 1
            reply = await self._request("/api/chat", body)
            return self._parse(reply)
