"""Test dei nodi d'ingresso del grafo: taglio cronologia, router e rifiuto."""

from langchain_core.messages import AIMessage, HumanMessage

from agente.istruzioni import TESTO_MEDICO
from agente.nodi.rifiuto import nodo_rifiuto
from agente.nodi.router import crea_nodo_router
from agente.nodi.taglio_cronologia import crea_nodo_taglio
from tests.aiuti import esegui_nodo  # mini-grafo con il solo nodo: (stato_finale, eventi_custom)
from tests.finti import ModelloFinto, ModelloRotto


async def test_taglio_tiene_ultimi_messaggi():
    msgs = [HumanMessage(f"m{i}", id=str(i)) for i in range(10)]
    stato, _ = await esegui_nodo(crea_nodo_taglio(6, 6000, 0), {"messaggi": msgs})
    # 6 messaggi precedenti + quello corrente.
    assert [m.content for m in stato["messaggi"]] == [f"m{i}" for i in range(3, 10)]


async def test_contesto_troppo_lungo():
    stato, _ = await esegui_nodo(crea_nodo_taglio(6, 10, 0), {"messaggi": [HumanMessage("x" * 400, id="1")]})
    assert stato["errore"] == "contesto_troppo_lungo"


async def test_router_allergeni_e_ambito():
    m = ModelloFinto([AIMessage('{"ambito":"in_ambito","allergeni_nuovi":["arachidi"],"allergeni_altri":["Kiwi"]}')])
    stato, _ = await esegui_nodo(
        crea_nodo_router(m),
        {"messaggi": [HumanMessage("allergico ad arachidi e kiwi")], "allergeni_utente": ["latte"]},
    )
    assert stato["ambito"] == "in_ambito" and stato["allergeni_utente"] == ["latte", "arachidi", "altro:kiwi"]


async def test_router_json_rotto_va_in_ambito():
    stato, _ = await esegui_nodo(crea_nodo_router(ModelloFinto([AIMessage("boh")])), {"messaggi": [HumanMessage("ciao")]})
    assert stato["ambito"] == "in_ambito"


async def test_router_modello_irraggiungibile():
    stato, _ = await esegui_nodo(crea_nodo_router(ModelloRotto()), {"messaggi": [HumanMessage("ciao")]})
    assert stato["errore"] == "modello_non_raggiungibile"


async def test_rifiuto_medico_emette_token():
    stato, eventi = await esegui_nodo(nodo_rifiuto, {"messaggi": [HumanMessage("dieta per diabete")], "ambito": "medico"})
    assert stato["messaggi"][-1].content == TESTO_MEDICO
    assert eventi == [{"evento": "token", "dati": {"testo": TESTO_MEDICO}}]
