"""Costruzione del grafo LangGraph dell'agente (specifica 5.3).

    START → taglio_cronologia → router ─┬─ (fuori ambito / medico) → rifiuto → END
                                        └─ (in ambito) → agente ⇄ strumenti
                                                           └─ (risposta) → finalizza → END
    Ogni nodo che imposta `errore` porta al nodo errore → END.
"""

from langgraph.graph import END, START, StateGraph

from agente.archi import crea_dopo_agente, dopo_router, dopo_strumenti, dopo_taglio
from agente.config import Impostazioni
from agente.nodi.agente import crea_nodo_agente
from agente.nodi.errore import crea_nodo_errore
from agente.nodi.finalizza import crea_nodo_finalizza
from agente.nodi.rifiuto import nodo_rifiuto
from agente.nodi.router import crea_nodo_router
from agente.nodi.strumenti import Esecutore, crea_nodo_strumenti
from agente.nodi.taglio_cronologia import crea_nodo_taglio
from agente.stato import StatoAgente


def costruisci_grafo(modello_agente, modello_router, esegui: Esecutore, imp: Impostazioni, token_fissi: int = 0):
    """Crea e compila il grafo.

    - modello_agente: modello con gli strumenti già collegati (bind_tools);
    - modello_router: modello semplice (lo schema JSON lo applica il nodo router);
    - esegui: funzione che chiama gli strumenti sul server MCP;
    - token_fissi: token occupati da prompt di sistema e schemi degli strumenti.
    """
    grafo = StateGraph(StatoAgente)

    # Nodi
    grafo.add_node("taglio_cronologia", crea_nodo_taglio(imp.cronologia_max_messaggi, imp.contesto_budget_token, token_fissi))
    grafo.add_node("router", crea_nodo_router(modello_router))
    grafo.add_node("rifiuto", nodo_rifiuto)
    grafo.add_node("agente", crea_nodo_agente(modello_agente))
    grafo.add_node("strumenti", crea_nodo_strumenti(esegui))
    grafo.add_node("finalizza", crea_nodo_finalizza(esegui, imp.prodotti_recenti_max))
    grafo.add_node("errore", crea_nodo_errore(imp.max_iterazioni))

    # Archi: la lista indica i nodi raggiungibili (serve anche per disegnare il grafo).
    grafo.add_edge(START, "taglio_cronologia")
    grafo.add_conditional_edges("taglio_cronologia", dopo_taglio, ["router", "errore"])
    grafo.add_conditional_edges("router", dopo_router, ["agente", "rifiuto", "errore"])
    grafo.add_conditional_edges("agente", crea_dopo_agente(imp.max_iterazioni), ["strumenti", "finalizza", "errore"])
    grafo.add_conditional_edges("strumenti", dopo_strumenti, ["agente", "errore"])
    grafo.add_edge("rifiuto", END)
    grafo.add_edge("finalizza", END)
    grafo.add_edge("errore", END)

    return grafo.compile()
