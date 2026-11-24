import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.repository import RepositoryMemoria


def sse_finto(eventi: list[tuple[str, object]]) -> str:
    import json
    return "".join(f"event: {n}\ndata: {json.dumps(d)}\n\n" for n, d in eventi)


@pytest.fixture
def client(monkeypatch):
    app.state.repo = RepositoryMemoria()
    app.state.agente_url = "http://agente-test"
    with TestClient(app) as c:
        yield c
    del app.state.repo
    del app.state.agente_url


@pytest.fixture
def agente_finto(monkeypatch):
    richieste: list[dict] = []
    risposta = {"eventi": []}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/stato":
            return httpx.Response(200, json={"agente": "ok", "modello": "ok", "mcp": "ok", "ricerca": "ok"})
        import json
        richieste.append(json.loads(request.content))
        return httpx.Response(200, text=sse_finto(risposta["eventi"]), headers={"content-type": "text/event-stream"})

    trasporto = httpx.MockTransport(handler)
    originale = httpx.AsyncClient

    def costruisci(*args, **kwargs):
        kwargs["transport"] = trasporto
        return originale(*args, **kwargs)

    monkeypatch.setattr("app.agente.httpx.AsyncClient", costruisci)
    return richieste, risposta
