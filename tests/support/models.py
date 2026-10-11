import json
from collections.abc import Callable

import httpx

from grl.models.client import ChatClient
from grl.models.registry import ModelSpec

Responder = Callable[[str, list[dict]], str]


def completion(text: str, model: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "model": model,
            "choices": [
                {"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 50, "completion_tokens": 3},
        },
    )


def client_factory(responder: Responder) -> Callable[[ModelSpec], ChatClient]:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        reply = responder(body["model"], body["messages"])
        if reply.startswith("HTTP "):
            return httpx.Response(int(reply.split()[1]), text="boom")
        return completion(reply, body["model"])

    def factory(spec: ModelSpec) -> ChatClient:
        return ChatClient(spec, transport=httpx.MockTransport(handler), sleep=lambda _: None)

    return factory


def by_model(answers: dict[str, str]) -> Responder:
    return lambda model, messages: answers[model]
