import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.api.main import app  # noqa: E402
from app.core import data, llm  # noqa: E402

client = TestClient(app)


@pytest.fixture(autouse=True)
def fake_data(events, monkeypatch):
    def fake_fetch(match_id):
        if match_id == 404:
            raise data.MatchNotFoundError("não existe")
        return events

    monkeypatch.setattr(data, "fetch_events", fake_fetch)
    monkeypatch.setattr(llm, "generate", lambda *a, **k: "texto gerado")


def test_health():
    assert client.get("/health").status_code == 200


def test_match_summary_ok():
    r = client.post("/match_summary", json={"match_id": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["summary"] == "texto gerado"
    assert body["score"]["home_score"] == 2
    assert any(e["kind"] == "gol" for e in body["key_events"])


def test_match_summary_validation_and_not_found():
    assert client.post("/match_summary", json={"match_id": "abc"}).status_code == 422
    assert client.post("/match_summary", json={"match_id": 0}).status_code == 422
    assert client.post("/match_summary", json={"match_id": 404}).status_code == 404


def test_player_profile():
    r = client.post("/player_profile", json={"match_id": 1, "player_name": "caio"})
    assert r.status_code == 200 and r.json()["gols"] == 1
    r = client.post("/player_profile", json={"match_id": 1, "player_name": "zzzz"})
    assert r.status_code == 404 and "sugestoes" in r.json()["detail"]


def test_narration_styles():
    for style in ("formal", "humoristico", "tecnico"):
        r = client.post("/match_narration", json={"match_id": 1, "style": style})
        assert r.status_code == 200 and r.json()["style"] == style
    assert client.post("/match_narration", json={"match_id": 1, "style": "x"}).status_code == 422


def test_llm_unavailable_returns_503(monkeypatch):
    def boom(*a, **k):
        raise llm.LLMUnavailableError("sem chave")

    monkeypatch.setattr(llm, "generate", boom)
    assert client.post("/match_summary", json={"match_id": 1}).status_code == 503
