import httpx
import pytest
from fastapi.testclient import TestClient

from app import backend
from app.main import app

ID = "11111111-1111-1111-1111-111111111111"
ALTRO_ID = "22222222-2222-2222-2222-222222222222"

CONV_RIGA = {"id": ID, "titolo": "Biscotti senza noci", "aggiornata_il": "2026-11-24T10:42:00+00:00"}
ALTRA_RIGA = {"id": ALTRO_ID, "titolo": "Yogurt", "aggiornata_il": "2026-11-20T10:42:00+00:00"}

SCHEDA = {
    "codice_a_barre": "8000000000001", "nome": "Biscotti integrali", "marca": "Marca X", "nutriscore": "b",
    "valori_100g": {"energia_kcal": 430, "zuccheri": 18.5, "proteine": None},
    "allergeni": [{"allergene": "frutta_a_guscio", "esito": "assente", "campo": None, "dettaglio": "x"},
                  {"allergene": "latte", "esito": "non_verificabile", "campo": None, "dettaglio": "x"},
                  {"allergene": "glutine", "esito": "presente", "campo": "allergens_tags", "dettaglio": "x"}],
}


def messaggio(ruolo="assistente", contenuto="ciao", **extra):
    base = {"id": "m1", "ruolo": ruolo, "contenuto": contenuto, "fonti": [], "strumenti": [],
            "schede_prodotto": [], "errore": False, "creato_il": "2026-11-24T10:42:00+00:00"}
    return {**base, **extra}


class BackendFinto:
    def __init__(self):
        self.risposte: dict[tuple[str, str], tuple[int, object]] = {}
        self.stream = b""
        self.chiamate: list[tuple[str, str]] = []

    def imposta(self, metodo, percorso, corpo, stato=200):
        self.risposte[(metodo, percorso)] = (stato, corpo)

    def __call__(self, request: httpx.Request) -> httpx.Response:
        chiave = (request.method, request.url.path)
        self.chiamate.append(chiave)
        if request.url.path.endswith("/messaggi"):
            return httpx.Response(200, content=self.stream, headers={"content-type": "text/event-stream"})
        if chiave not in self.risposte:
            return httpx.Response(404, json={"detail": "non trovata"})
        stato, corpo = self.risposte[chiave]
        if stato == 204:
            return httpx.Response(204)
        return httpx.Response(stato, json=corpo)


@pytest.fixture
def be(monkeypatch):
    finto = BackendFinto()
    originale = httpx.AsyncClient

    def costruisci(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(finto)
        return originale(*args, **kwargs)

    monkeypatch.setattr("app.backend.httpx.AsyncClient", costruisci)
    finto.imposta("GET", "/api/chat", [CONV_RIGA, ALTRA_RIGA])
    finto.imposta("GET", "/api/chat/cestino", [])
    return finto


@pytest.fixture
def client():
    return TestClient(app)
