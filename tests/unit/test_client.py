import json

import httpx
import pytest

from grl.errors import InvalidInputError, ModelError
from grl.models.client import ChatClient, Message
from grl.models.registry import ModelSpec


def spec(**overrides) -> ModelSpec:
    fields = {"name": "m", "base_url": "http://127.0.0.1:8080/v1", "model": "local-model"}
    return ModelSpec.model_validate({**fields, **overrides})


def completion_body(text: str = "Antwort: B") -> dict:
    return {
        "model": "served-model",
        "choices": [{"message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 4},
    }


def client(handler, model: ModelSpec | None = None, env: dict | None = None) -> ChatClient:
    return ChatClient(
        model or spec(),
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
        env=env or {},
    )


MESSAGES = [Message(role="system", content="s"), Message(role="user", content="u")]


def test_sends_openai_chat_request_with_decoding_settings():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=completion_body())

    model = spec(extra_body={"chat_template_kwargs": {"enable_thinking": False}})
    result = client(handler, model).complete(MESSAGES)
    assert seen["url"] == "http://127.0.0.1:8080/v1/chat/completions"
    body = seen["body"]
    assert body["model"] == "local-model"
    assert body["messages"] == [
        {"role": "system", "content": "s"},
        {"role": "user", "content": "u"},
    ]
    assert (body["temperature"], body["top_p"], body["seed"], body["max_tokens"]) == (0, 1, 7, 512)
    assert body["chat_template_kwargs"] == {"enable_thinking": False}
    assert result.text == "Antwort: B"
    assert result.finish_reason == "stop"
    assert (result.prompt_tokens, result.completion_tokens) == (120, 4)
    assert result.server_model == "served-model"
    assert result.latency_s >= 0
    assert result.attempts == 1


def test_api_key_is_read_from_environment():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"] = request.headers.get("authorization")
        return httpx.Response(200, json=completion_body())

    model = spec(api_key_env="TEST_KEY")
    client(handler, model, env={"TEST_KEY": "secret"}).complete(MESSAGES)
    assert seen["auth"] == "Bearer secret"


def test_missing_api_key_variable_is_an_input_error():
    with pytest.raises(InvalidInputError, match="TEST_KEY"):
        client(lambda r: httpx.Response(200), spec(api_key_env="TEST_KEY")).complete(MESSAGES)


def test_server_errors_are_retried_then_succeed():
    responses = iter([httpx.Response(503), httpx.Response(200, json=completion_body())])
    result = client(lambda r: next(responses)).complete(MESSAGES)
    assert result.attempts == 2


def test_transport_errors_exhaust_retries():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused", request=request)

    with pytest.raises(ModelError, match="3 attempts"):
        client(handler).complete(MESSAGES)


def test_client_errors_are_not_retried():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(400, text="context length exceeded")

    with pytest.raises(ModelError, match="context length exceeded"):
        client(handler).complete(MESSAGES)
    assert len(calls) == 1


def test_malformed_response_is_a_model_error():
    with pytest.raises(ModelError, match="unexpected response"):
        client(lambda r: httpx.Response(200, json={"choices": []})).complete(MESSAGES)


def test_missing_usage_is_allowed():
    body = completion_body()
    del body["usage"]
    result = client(lambda r: httpx.Response(200, json=body)).complete(MESSAGES)
    assert result.prompt_tokens is None


def test_served_models_lists_ids():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == "http://127.0.0.1:8080/v1/models"
        return httpx.Response(200, json={"data": [{"id": "a"}, {"id": "b"}]})

    assert client(handler).served_models() == ["a", "b"]


def test_logprobs_are_requested_and_parsed():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        body = completion_body("Antwort: B")
        body["choices"][0]["logprobs"] = {
            "content": [
                {"token": "Antwort", "logprob": -0.01, "top_logprobs": []},
                {"token": ":", "logprob": -0.02, "top_logprobs": []},
                {
                    "token": " B",
                    "logprob": -0.2,
                    "top_logprobs": [
                        {"token": " B", "logprob": -0.2},
                        {"token": " A", "logprob": -1.8},
                    ],
                },
            ]
        }
        return httpx.Response(200, json=body)

    result = client(handler).complete(MESSAGES, logprobs=True)
    assert seen["body"]["logprobs"] is True
    assert seen["body"]["top_logprobs"] == 10
    assert [t.token for t in result.logprobs] == ["Antwort", ":", " B"]
    assert result.logprobs[2].top == {" B": -0.2, " A": -1.8}


def test_logprobs_are_not_requested_by_default():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=completion_body())

    assert client(handler).complete(MESSAGES).logprobs is None
    assert "logprobs" not in seen["body"]


def test_max_tokens_can_be_raised_for_a_single_call():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=completion_body())

    client(handler).complete(MESSAGES, max_tokens=4000)
    assert seen["body"]["max_tokens"] == 4000
