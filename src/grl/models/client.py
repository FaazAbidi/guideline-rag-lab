import os
import time
from collections.abc import Callable, Mapping
from typing import Any, Literal

import httpx
from pydantic import BaseModel, ConfigDict

from grl.errors import InvalidInputError, ModelError
from grl.models.registry import ModelSpec

_RETRY_STATUS = {408, 429}
_TOP_LOGPROBS = 10


class Message(BaseModel):
    model_config = ConfigDict(frozen=True)

    role: Literal["system", "user", "assistant"]
    content: str


class TokenLogprob(BaseModel):
    token: str
    logprob: float
    top: dict[str, float]


class Completion(BaseModel):
    text: str
    finish_reason: str | None
    prompt_tokens: int | None
    completion_tokens: int | None
    latency_s: float
    server_model: str | None
    attempts: int
    logprobs: list[TokenLogprob] | None = None
    server_timings: dict[str, Any] | None = None


class ChatClient:
    def __init__(
        self,
        spec: ModelSpec,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        env: Mapping[str, str] = os.environ,
    ):
        self.spec = spec
        self._transport = transport
        self._sleep = sleep
        self._env = env

    def _headers(self) -> dict[str, str]:
        if self.spec.api_key_env is None:
            return {}
        key = self._env.get(self.spec.api_key_env)
        if not key:
            raise InvalidInputError(
                f"Model {self.spec.name} needs the environment variable {self.spec.api_key_env}"
            )
        return {"Authorization": f"Bearer {key}"}

    def _http(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.spec.base_url.rstrip("/") + "/",
            headers=self._headers(),
            timeout=self.spec.timeout_s,
            transport=self._transport,
        )

    def complete(
        self, messages: list[Message], logprobs: bool = False, max_tokens: int | None = None
    ) -> Completion:
        decoding = self.spec.decoding
        body: dict[str, Any] = {
            "model": self.spec.model,
            "messages": [message.model_dump() for message in messages],
            "temperature": decoding.temperature,
            "top_p": decoding.top_p,
            "max_tokens": max_tokens or decoding.max_tokens,
            **({"seed": decoding.seed} if decoding.seed is not None else {}),
            **({"logprobs": True, "top_logprobs": _TOP_LOGPROBS} if logprobs else {}),
            **self.spec.extra_body,
        }
        attempts = self.spec.max_retries + 1
        with self._http() as http:
            for attempt in range(1, attempts + 1):
                started = time.perf_counter()
                try:
                    response = http.post("chat/completions", json=body)
                except httpx.TransportError as error:
                    failure = f"{type(error).__name__}: {error}"
                else:
                    if response.status_code < 400:
                        return _completion(response, time.perf_counter() - started, attempt)
                    failure = f"HTTP {response.status_code}: {response.text[:500]}"
                    if response.status_code < 500 and response.status_code not in _RETRY_STATUS:
                        raise ModelError(f"{self.spec.name} rejected the request ({failure})")
                if attempt < attempts:
                    self._sleep(2 ** (attempt - 1))
        raise ModelError(f"{self.spec.name} failed after {attempts} attempts ({failure})")

    def served_models(self) -> list[str]:
        with self._http() as http:
            try:
                response = http.get("models")
                response.raise_for_status()
                return [entry["id"] for entry in response.json()["data"]]
            except (httpx.HTTPError, KeyError, TypeError, ValueError) as error:
                raise ModelError(f"Cannot list models at {self.spec.base_url}: {error}") from error


def _completion(response: httpx.Response, latency: float, attempts: int) -> Completion:
    try:
        data = response.json()
        choice = data["choices"][0]
        usage = data.get("usage") or {}
        return Completion(
            text=choice["message"]["content"] or "",
            finish_reason=choice.get("finish_reason"),
            prompt_tokens=usage.get("prompt_tokens"),
            completion_tokens=usage.get("completion_tokens"),
            latency_s=latency,
            server_model=data.get("model"),
            attempts=attempts,
            logprobs=_logprobs(choice.get("logprobs")),
            server_timings=data.get("timings"),
        )
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ModelError(f"unexpected response: {response.text[:300]}") from error


def _logprobs(data: dict[str, Any] | None) -> list[TokenLogprob] | None:
    if not data or data.get("content") is None:
        return None
    return [
        TokenLogprob(
            token=entry["token"],
            logprob=entry["logprob"],
            top={top["token"]: top["logprob"] for top in entry.get("top_logprobs") or []},
        )
        for entry in data["content"]
    ]
