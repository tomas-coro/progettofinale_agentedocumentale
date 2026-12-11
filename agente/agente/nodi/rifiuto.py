"""Nodo `rifiuto`: risposta fissa per domande fuori ambito o mediche (senza modello)."""

from langchain_core.messages import AIMessage
from langgraph.config import get_stream_writer

from agente.istruzioni import TESTO_FUORI_AMBITO, TESTO_MEDICO
from agente.stato import StatoAgente


async def nodo_rifiuto(stato: StatoAgente) -> dict:
    testo = TESTO_MEDICO if stato.get("ambito") == "medico" else TESTO_FUORI_AMBITO

    # Lo inviamo come evento `token`: l'interfaccia lo mostra come una risposta normale.
    writer = get_stream_writer()
    writer({"evento": "token", "dati": {"testo": testo}})

    return {"messaggi": [AIMessage(testo)]}
