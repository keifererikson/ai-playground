import os

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from ai.llm_manager import LLMManager
from ai.providers.base import LLMProvider
from app import crud, models
from app.api.v1.dependencies import verify_captcha
from app.api.v1.endpoints import playground
from app.database import get_db


class FakeChat:
    def __init__(self, provider, model, temperature):
        self.provider, self.model, self.temperature = provider, model, temperature

    async def ainvoke(self, messages):
        self.provider.calls.append((self.model, self.temperature))
        if self.model == "fixed-temp" and self.temperature is not None:
            raise ValueError("Unsupported value: 'temperature'")
        return AIMessage(content=f"{self.model} says hi")


class FakeProvider(LLMProvider):
    preferred_models = ("mini",)

    def __init__(self, available, embedding_model=None):
        super().__init__("key")
        self.available = available
        self.embedding_model = embedding_model
        self.calls = []

    def _chat_model(self, model, temperature):
        return FakeChat(self, model, temperature)

    async def list_models(self):
        return self.available

    async def get_embedding_model(self):
        return self.embedding_model

    async def generate_embedding(self, text):
        return [0.1] * 20


@pytest.fixture
def saved():
    return models.Settings(id=1, provider="openai", model="retired", temperature=0.5)


@pytest.fixture
def providers():
    return {
        "openai": FakeProvider(["big", "fixed-temp", "small-mini"], "embedder"),
        "gemini": FakeProvider(["flash"]),
    }


@pytest.fixture
def client(monkeypatch, saved, providers):
    async def get_saved(db):
        return saved

    monkeypatch.setattr(crud, "get_settings", get_saved)
    manager = object.__new__(LLMManager)
    manager.providers = providers
    app = FastAPI()
    app.state.llm_manager = manager
    app.include_router(playground.router)
    app.dependency_overrides[get_db] = lambda: None
    app.dependency_overrides[verify_captcha] = lambda: None
    return TestClient(app)


def test_settings_replace_a_retired_model(client):
    body = client.get("/settings").json()
    assert (body["provider"], body["model"]) == ("openai", "small-mini")
    assert body["model"] in body["available_models"]


def test_settings_replace_an_unavailable_provider(client, saved):
    saved.provider = "gone"
    assert client.get("/settings").json()["provider"] == "openai"


def test_settings_without_providers(client, providers):
    providers.clear()
    assert client.get("/settings").status_code == 503


def test_settings_cannot_be_written(client):
    assert client.put("/settings", json={"temperature": 2}).status_code == 405


def test_prompt_uses_the_requested_settings(client, providers):
    body = {"prompt": "hi", "provider": "gemini", "model": "flash", "temperature": 0.2}
    assert client.post("/test", json=body).json() == {"response": "flash says hi"}
    assert providers["gemini"].calls == [("flash", 0.2)]
    assert providers["openai"].calls == []


def test_prompt_without_settings_uses_the_defaults(client):
    response = client.post("/test", json={"prompt": "hi"})
    assert response.json() == {"response": "small-mini says hi"}


@pytest.mark.parametrize("extra", [{"provider": "nope"}, {"model": "retired"}])
def test_prompt_rejects_unknown_choices(client, extra):
    assert client.post("/test", json={"prompt": "hi", **extra}).status_code == 400


def test_prompt_retries_when_temperature_is_rejected(client, providers):
    body = {"prompt": "hi", "model": "fixed-temp", "temperature": 0.7}
    assert client.post("/test", json=body).status_code == 200
    assert providers["openai"].calls == [("fixed-temp", 0.7), ("fixed-temp", None)]


def test_embedding_follows_the_requested_provider(client):
    assert client.post("/embed", json={"text": "hi"}).json()["model"] == "embedder"
    unsupported = client.post("/embed", json={"text": "hi", "provider": "gemini"})
    assert unsupported.status_code == 400


def test_captcha_is_still_required(client):
    client.app.dependency_overrides.pop(verify_captcha)
    os.environ.pop("HCAPTCHA_SECRET_KEY", None)
    assert client.post("/test", json={"prompt": "hi"}).status_code != 200
