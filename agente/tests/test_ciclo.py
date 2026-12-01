"""Test del ciclo agente ↔ strumenti e degli archi condizionali."""

import httpx
import openai
import pytest
from langchain_core.messages import AIMessage, HumanMessage

from agente.archi import crea_dopo_agente, dopo_router
from agente.nodi.agente import crea_nodo_agente
from agente.nodi.strumenti import ErroreArgomenti, crea_nodo_strumenti
from tests.aiuti import esegui_nodo
from tests.finti import ModelloFinto


async def test_strumenti_emette_eventi_e_toolmessage():
    async def esegui(nome, arg):
        return {"esito": "ok", "prodotti": []}

    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "cerca_prodotto", "args": {"nome": "x"}}])
    stato, eventi = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert [e["evento"] for e in eventi] == ["strumento_inizio", "strumento_fine"]
    assert eventi[1]["dati"]["esito"] == "ok" and stato["messaggi"][-1].tool_call_id == "t1"


async def test_argomenti_sbagliati_tornano_al_modello():
    async def esegui(nome, arg):
        raise ErroreArgomenti("strumento inesistente: boh")

    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "boh", "args": {}}])
    stato, _ = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert "argomenti_non_validi" in stato["messaggi"][-1].content and not stato.get("errore")


async def test_server_giu():
    async def esegui(nome, arg):
        raise ConnectionError()

    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "cerca_prodotto", "args": {}}])
    stato, _ = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert stato["errore"] == "strumento_non_disponibile"


def test_archi():
    dopo_agente = crea_dopo_agente(6)
    con_tool = AIMessage("", tool_calls=[{"id": "1", "name": "x", "args": {}}])
    assert dopo_agente({"messaggi": [con_tool], "iterazioni": 5}) == "strumenti"
    assert dopo_agente({"messaggi": [con_tool], "iterazioni": 6}) == "errore"
    assert dopo_agente({"messaggi": [AIMessage("fine")], "iterazioni": 6}) == "finalizza"
    assert dopo_router({"ambito": "medico"}) == "rifiuto"
    assert dopo_router({"ambito": "in_ambito", "errore": "modello_non_raggiungibile"}) == "errore"


async def test_agente_mette_allergeni_nel_prompt():
    m = ModelloFinto([AIMessage("ok")])
    stato, _ = await esegui_nodo(
        crea_nodo_agente(m), {"messaggi": [HumanMessage("ciao")], "allergeni_utente": ["arachidi", "altro:kiwi"]}
    )
    prompt = m.chiamate[0][0].content
    assert "arachidi" in prompt and "kiwi" in prompt and stato["iterazioni"] == 1


RICHIESTA_FINTA = httpx.Request("POST", "http://lmstudio-finto/v1/chat/completions")


@pytest.mark.parametrize(
    "eccezione",
    [
        # Connessione chiusa a metà streaming (LM Studio fermato mentre risponde).
        httpx.RemoteProtocolError("peer closed connection", request=RICHIESTA_FINTA),
        # LM Studio risponde con un errore HTTP (es. modello non caricato, contesto oltre il limite).
        openai.BadRequestError("errore", response=httpx.Response(400, request=RICHIESTA_FINTA), body=None),
    ],
)
async def test_errori_di_lm_studio_a_meta_risposta(eccezione):
    from tests.finti import ModelloCheCade

    stato, _ = await esegui_nodo(
        crea_nodo_agente(ModelloCheCade(eccezione=eccezione)), {"messaggi": [HumanMessage("x")]}
    )
    assert stato["errore"] == "modello_non_raggiungibile"


@pytest.mark.parametrize(
    "eccezione",
    [
        httpx.ReadTimeout("timeout", request=RICHIESTA_FINTA),
        openai.BadRequestError("errore", response=httpx.Response(400, request=RICHIESTA_FINTA), body=None),
    ],
)
async def test_router_errori_di_lm_studio(eccezione):
    from agente.nodi.router import crea_nodo_router
    from tests.finti import ModelloCheCade

    stato, _ = await esegui_nodo(
        crea_nodo_router(ModelloCheCade(parole=[], eccezione=eccezione)), {"messaggi": [HumanMessage("x")]}
    )
    assert stato["errore"] == "modello_non_raggiungibile"
