import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.evaluate import call_model


def test_call_ollama_native_api_applies_model_variant(monkeypatch):
    observed = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "message": {"content": json.dumps({"ok": True})},
                "prompt_eval_count": 17,
                "eval_count": 4,
            }

    def fake_post(url, *, json, headers, timeout):
        observed.update(url=url, payload=json, headers=headers, timeout=timeout)
        return Response()

    monkeypatch.setattr("eval.evaluate.requests.post", fake_post)
    content, prompt_tokens, completion_tokens = call_model(
        {
            "base_url": "http://localhost:11434/v1/",
            "api_key": "ollama",
            "timeout_s": 30,
            "provider": "ollama",
        },
        "qwen3:latest",
        [
            {"role": "system", "content": "System prompt"},
            {"role": "user", "content": "User prompt"},
        ],
        {
            "temperature": 0.0,
            "seed": 42,
            "max_tokens": 128,
            "response_format": "json_object",
            "enable_thinking": False,
        },
    )

    assert observed["url"] == "http://localhost:11434/api/chat"
    assert observed["payload"]["format"] == "json"
    assert observed["payload"]["think"] is False
    assert observed["payload"]["options"]["num_predict"] == 128
    assert observed["payload"]["model"] == "qwen3:latest"
    assert observed["headers"]["Authorization"] == "Bearer ollama"
    assert observed["timeout"] == 30
    assert json.loads(content) == {"ok": True}
    assert (prompt_tokens, completion_tokens) == (17, 4)


def test_openai_compatible_provider_uses_chat_completions(monkeypatch):
    observed = {}

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [{"message": {"content": '{"ok": true}'}}],
                "usage": {"prompt_tokens": 8, "completion_tokens": 2},
            }

    def fake_post(url, *, json, headers, timeout):
        observed.update(url=url, payload=json, headers=headers, timeout=timeout)
        return Response()

    monkeypatch.setattr("eval.evaluate.requests.post", fake_post)
    content, prompt_tokens, completion_tokens = call_model(
        {"base_url": "http://localhost:8000/v1", "timeout_s": 10, "provider": "vllm"},
        "test-model",
        [{"role": "user", "content": "Return JSON"}],
        {"response_format": "json_object"},
    )

    assert observed["url"] == "http://localhost:8000/v1/chat/completions"
    assert observed["payload"]["response_format"] == {"type": "json_object"}
    assert json.loads(content) == {"ok": True}
    assert (prompt_tokens, completion_tokens) == (8, 2)
