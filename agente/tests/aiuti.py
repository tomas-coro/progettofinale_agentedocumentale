"""Funzioni di aiuto per i test dei nodi."""

from langgraph.graph import END, START, StateGraph

from agente.stato import StatoAgente


async def esegui_nodo(nodo, stato_iniziale: dict) -> tuple[dict, list[dict]]:
    """Esegue un solo nodo dentro un mini-grafo START → nodo → END.

    Serve un grafo vero perché `get_stream_writer()` funziona solo lì.
    Restituisce lo stato finale e gli eventi personalizzati emessi dal nodo.
    """
    grafo = StateGraph(StatoAgente)
    grafo.add_node("nodo", nodo)
    grafo.add_edge(START, "nodo")
    grafo.add_edge("nodo", END)
    app = grafo.compile()

    stato: dict = {}
    eventi: list[dict] = []
    async for modo, dati in app.astream(stato_iniziale, stream_mode=["values", "custom"]):
        if modo == "custom":
            eventi.append(dati)
        else:
            stato = dati
    return stato, eventi


async def esegui_grafo(grafo, stato_iniziale: dict) -> tuple[dict, list[dict]]:
    """Esegue un grafo già compilato; restituisce lo stato finale e gli eventi personalizzati."""
    stato: dict = {}
    eventi: list[dict] = []
    async for modo, dati in grafo.astream(stato_iniziale, stream_mode=["values", "custom"]):
        if modo == "custom":
            eventi.append(dati)
        else:
            stato = dati
    return stato, eventi
