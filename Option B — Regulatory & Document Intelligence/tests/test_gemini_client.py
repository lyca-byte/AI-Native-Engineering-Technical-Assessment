
from types import SimpleNamespace

import pytest

from app.services import gemini_client


def test_generate_answer_returns_gemini_response(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            assert kwargs["model"] == gemini_client.settings.gemini_model
            assert kwargs["contents"] == "Test prompt"
            return SimpleNamespace(text="  Test answer  ")

    class FakeClient:
        def __init__(self, api_key):
            assert api_key == "test-api-key"
            self.models = FakeModels()

    monkeypatch.setattr(
        gemini_client.settings,
        "gemini_api_key",
        "test-api-key",
    )
    monkeypatch.setattr(
        gemini_client.genai,
        "Client",
        FakeClient,
    )

    result = gemini_client.generate_answer("Test prompt")

    assert result == "Test answer"


def test_generate_answer_rejects_empty_prompt():
    with pytest.raises(ValueError, match="Prompt must not be empty"):
        gemini_client.generate_answer("   ")


def test_generate_answer_rejects_missing_api_key(monkeypatch):
    monkeypatch.setattr(
        gemini_client.settings,
        "gemini_api_key",
        "",
    )

    with pytest.raises(RuntimeError, match="API key is not configured"):
        gemini_client.generate_answer("Test prompt")


def test_generate_answer_rejects_empty_response(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text="  ")

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(
        gemini_client.settings,
        "gemini_api_key",
        "test-api-key",
    )
    monkeypatch.setattr(
        gemini_client.genai,
        "Client",
        FakeClient,
    )

    with pytest.raises(RuntimeError, match="empty or invalid response"):
        gemini_client.generate_answer("Test prompt")


def test_generate_answer_rejects_response_without_text_attribute(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace()

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(
        gemini_client.settings,
        "gemini_api_key",
        "test-api-key",
    )
    monkeypatch.setattr(
        gemini_client.genai,
        "Client",
        FakeClient,
    )

    with pytest.raises(RuntimeError, match="empty or invalid response"):
        gemini_client.generate_answer("Test prompt")


def test_generate_answer_rejects_non_string_response(monkeypatch):
    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(text=12345)

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    monkeypatch.setattr(
        gemini_client.settings,
        "gemini_api_key",
        "test-api-key",
    )
    monkeypatch.setattr(
        gemini_client.genai,
        "Client",
        FakeClient,
    )

    with pytest.raises(RuntimeError, match="empty or invalid response"):
        gemini_client.generate_answer("Test prompt")

