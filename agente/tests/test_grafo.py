"""Test del grafo completo: percorsi dalla domanda alla fine del turno."""

from langchain_core.messages import AIMessage, HumanMessage

from agente.config import Impostazioni
from agente.grafo import costruisci_grafo
from agente.istruzioni import TESTO_FUORI_AMBITO, TESTO_MEDICO
from agente.nodi.errore import crea_nodo_errore
from tests.aiuti import esegui_grafo, esegui_nodo
from tests.finti import ModelloFinto, ModelloRotto

IN_AMBITO = '{"ambito":"in_ambito","allergeni_nuovi":[],"allergeni_altri":[]}'


def domanda(testo: str) -> dict:
    """Stato iniziale di un turno con una sola domanda dell'utente."""
    return {"messaggi": [HumanMessage(testo)], "allergeni_utente": [], "prodotti_recenti": [], "iterazioni": 0}


def router_in_ambito() -> ModelloFinto:
    return ModelloFinto([AIMessage(IN_AMBITO)])


def esegui_ok(prodotto: dict | None):
    """Esecutore finto: cerca_prodotto restituisce `prodotto` (o nessun prodotto)."""

    async def esegui(nome: str, argomenti: dict) -> dict:
        return {"esito": "ok", "prodotti": [prodotto] if prodotto else []}

    return esegui


async def test_fuori_ambito_non_chiama_agente(esegui_mai):
    router = ModelloFinto([AIMessage('{"ambito":"fuori_ambito","allergeni_nuovi":[],"allergeni_altri":[]}')])
    agente = ModelloFinto([])
    stato, _ = await esegui_grafo(costruisci_grafo(agente, router, esegui_mai, Impostazioni()), domanda("meteo?"))
    assert stato["messaggi"][-1].content == TESTO_FUORI_AMBITO and agente.chiamate == []


async def test_domanda_medica_va_al_rifiuto(esegui_mai):
    router = ModelloFinto([AIMessage('{"ambito":"medico","allergeni_nuovi":[],"allergeni_altri":[]}')])
    stato, eventi = await esegui_grafo(
        costruisci_grafo(ModelloFinto([]), router, esegui_mai, Impostazioni()), domanda("cura?")
    )
    assert stato["messaggi"][-1].content == TESTO_MEDICO
    assert eventi == [{"evento": "token", "dati": {"testo": TESTO_MEDICO}}]


async def test_percorso_con_strumento(prodotto_1):
    agente = ModelloFinto([
        AIMessage("", tool_calls=[{"id": "1", "name": "cerca_prodotto", "args": {"nome": "frollini dorati"}}]),
        AIMessage("I Frollini Dorati hanno Nutri-Score D."),
    ])
    stato, eventi = await esegui_grafo(
        costruisci_grafo(agente, router_in_ambito(), esegui_ok(prodotto_1), Impostazioni()), domanda("frollini?")
    )
    assert [e["evento"] for e in eventi][:2] == ["strumento_inizio", "strumento_fine"]
    assert stato["schede_prodotto"] and not stato.get("errore")


async def test_limite_iterazioni():
    chiamata = AIMessage("", tool_calls=[{"id": "1", "name": "cerca_prodotto", "args": {"nome": "x"}}])
    agente = ModelloFinto([chiamata] * 10)
    stato, _ = await esegui_grafo(
        costruisci_grafo(agente, router_in_ambito(), esegui_ok(None), Impostazioni(max_iterazioni=2)), domanda("x")
    )
    assert stato["errore"] == "limite_iterazioni"


async def test_modello_rotto(esegui_mai):
    stato, _ = await esegui_grafo(
        costruisci_grafo(ModelloRotto(), router_in_ambito(), esegui_mai, Impostazioni()), domanda("x")
    )
    assert stato["errore"] == "modello_non_raggiungibile"


async def test_contesto_troppo_lungo_non_chiama_router(esegui_mai):
    router = ModelloFinto([])
    grafo = costruisci_grafo(ModelloFinto([]), router, esegui_mai, Impostazioni(), token_fissi=100_000)
    stato, _ = await esegui_grafo(grafo, domanda("x"))
    assert stato["errore"] == "contesto_troppo_lungo" and router.chiamate == []


async def test_nodo_errore_sceglie_il_codice():
    nodo = crea_nodo_errore(max_iterazioni=3)
    stato, _ = await esegui_nodo(nodo, {"messaggi": [], "errore": "strumento_non_disponibile", "iterazioni": 5})
    assert stato["errore"] == "strumento_non_disponibile"  # un codice già impostato non si cambia
    stato, _ = await esegui_nodo(nodo, {"messaggi": [], "iterazioni": 3})
    assert stato["errore"] == "limite_iterazioni"
    stato, _ = await esegui_nodo(nodo, {"messaggi": [], "iterazioni": 1})
    assert stato["errore"] == "errore_interno"
