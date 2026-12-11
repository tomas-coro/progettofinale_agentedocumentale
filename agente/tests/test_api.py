"""Test dell'API HTTP: sequenza degli eventi SSE, errori, salute.

Nessuna rete: il grafo usa modelli finti e un esecutore finto.
"""

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from agente.api import crea_app, formatta_sse
from agente.config import Impostazioni
from agente.grafo import costruisci_grafo
from agente.istruzioni import AVVISO_ERRORE_ALLERGENI, MESSAGGI_ERRORE
from condivisi.contratti import EventoToken
from tests.finti import ModelloCheCade, ModelloFinto

IN_AMBITO = '{"ambito":"in_ambito","allergeni_nuovi":[],"allergeni_altri":[]}'


def eventi_sse(risposta) -> list[tuple[str, dict]]:
    """Legge il corpo SSE: blocchi separati da una riga vuota con «event:» e «data:»."""
    eventi = []
    for blocco in risposta.text.split("\n\n"):
        if not blocco.strip():
            continue
        righe = dict(riga.split(": ", 1) for riga in blocco.strip().split("\n"))
        eventi.append((righe["event"], json.loads(righe["data"])))
    return eventi


async def salute_ok() -> dict:
    return {"modello": "ok", "mcp": "ok"}


def client_per(agente, esegui) -> TestClient:
    router = ModelloFinto([AIMessage(IN_AMBITO)])
    grafo = costruisci_grafo(agente, router, esegui, Impostazioni())
    return TestClient(crea_app(grafo, salute_ok))


@pytest.fixture
def client_con_grafo_finto(prodotto_1) -> TestClient:
    agente = ModelloFinto([
        AIMessage("", tool_calls=[{"id": "1", "name": "cerca_prodotto", "args": {"nome": "frollini dorati"}}]),
        AIMessage("I Frollini Dorati hanno Nutri-Score D."),
    ])

    async def esegui(nome, argomenti):
        return {"esito": "ok", "prodotti": [prodotto_1]}

    return client_per(agente, esegui)


@pytest.fixture
def client_modello_che_cade_dopo_token(esegui_mai) -> TestClient:
    return client_per(ModelloCheCade(), esegui_mai)


@pytest.fixture
def client_salute_finta() -> TestClient:
    async def salute():
        return {"modello": "non_raggiungibile", "mcp": "ok"}

    return TestClient(crea_app(None, salute))


def test_formatta_sse():
    assert formatta_sse(EventoToken(testo="ciao")) == 'event: token\ndata: {"testo":"ciao"}\n\n'


def test_sequenza_eventi(client_con_grafo_finto):
    r = client_con_grafo_finto.post("/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "frollini?"}]})
    assert r.headers["content-type"].startswith("text/event-stream")
    eventi = eventi_sse(r)
    nomi = [n for n, _ in eventi]
    assert nomi[:2] == ["strumento_inizio", "strumento_fine"]
    assert "token" in nomi and nomi[-2:] == ["fonti", "fine"]
    fine = eventi[-1][1]
    assert fine["testo_completo"] == "".join(d["testo"] for n, d in eventi if n == "token")
    assert fine["testo_completo"].startswith("I Frollini Dorati hanno Nutri-Score D.")
    assert fine["schede_prodotto"][0]["codice_a_barre"] == "0000000000001"
    assert fine["prodotti_recenti"] == [{"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}]


@pytest.mark.parametrize(
    "corpo",
    [
        {"messaggi": []},
        {"messaggi": [{"ruolo": "assistente", "contenuto": "x"}]},
        {"messaggi": [{"ruolo": "utente", "contenuto": "   "}]},
    ],
)
def test_richiesta_non_valida_422(client_con_grafo_finto, corpo):
    assert client_con_grafo_finto.post("/chat", json=corpo).status_code == 422


def test_modello_cade_dopo_token(client_modello_che_cade_dopo_token):
    r = client_modello_che_cade_dopo_token.post(
        "/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "x"}], "allergeni_utente": ["arachidi"]}
    )
    eventi = eventi_sse(r)
    nome, dati = eventi[-1]
    assert "token" in [n for n, _ in eventi]
    assert nome == "errore" and dati["codice"] == "modello_non_raggiungibile" and dati["allergeni_utente"] == ["arachidi"]
    assert AVVISO_ERRORE_ALLERGENI in dati["messaggio"]


def test_router_non_emette_token(client_con_grafo_finto):
    r = client_con_grafo_finto.post("/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "frollini?"}]})
    assert all("ambito" not in d["testo"] for n, d in eventi_sse(r) if n == "token")


def test_senza_grafo_errore_strumento(client_salute_finta):
    # Il server MCP non era raggiungibile all'avvio: /chat risponde comunque con un evento errore.
    r = client_salute_finta.post(
        "/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "x"}], "allergeni_utente": ["latte"]}
    )
    assert eventi_sse(r) == [("errore", {
        "codice": "strumento_non_disponibile",
        "messaggio": MESSAGGI_ERRORE["strumento_non_disponibile"],
        "allergeni_utente": ["latte"],
        "prodotti_recenti": [],
    })]


def test_salute(client_salute_finta):
    assert client_salute_finta.get("/salute").json() == {"agente": "ok", "modello": "non_raggiungibile", "mcp": "ok"}
