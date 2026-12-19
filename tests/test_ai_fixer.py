import json

import pytest
import requests

from ops import ai_fixer


@pytest.mark.parametrize(("configured_model", "expected_model"), [
    (None, "gemini-3.5-flash-lite"),
    ("", "gemini-3.5-flash-lite"),
    ("custom-model", "custom-model"),
])
def test_propose_uses_compatible_generate_content_request(monkeypatch, configured_model, expected_model):
    if configured_model is None:
        monkeypatch.delenv("GEMINI_MODEL", raising=False)
    else:
        monkeypatch.setenv("GEMINI_MODEL", configured_model)
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(ai_fixer, "fetch_run_log", lambda run_id: "test log")

    def post(url, *, headers, json: dict, timeout):
        assert url == f"https://generativelanguage.googleapis.com/v1beta/models/{expected_model}:generateContent"
        assert headers == {"x-goog-api-key": "test-key"}
        assert json["systemInstruction"]["parts"][0]["text"]
        assert json["contents"][0]["parts"][0]["text"]
        assert json["generationConfig"] == {"responseMimeType": "application/json"}
        return response

    response = requests.Response()
    response.status_code = 200
    response._content = json.dumps({
        "candidates": [{"content": {"parts": [{"text": '{"edits": []}'}]}}],
    }).encode()
    monkeypatch.setattr(ai_fixer.requests, "post", post)

    assert ai_fixer.propose("testRun", "smoke test failed") == []
