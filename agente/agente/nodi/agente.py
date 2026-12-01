"""Nodo `agente`: il modello linguistico con gli strumenti collegati.

Il modello riceve il prompt di sistema (con gli allergeni dell'utente) e la
conversazione; risponde con del testo oppure chiedendo di usare uno strumento
(`tool_calls`). Il testo arriva all'interfaccia parola per parola grazie allo
stream "messages" di LangGraph (vedi api.py), quindi qui basta `ainvoke`.
"""

import httpx
import openai
from langchain_core.messages import SystemMessage

from agente.istruzioni import NESSUN_ALLERGENE, PROMPT_AGENTE
from agente.stato import StatoAgente

# Errori che significano «il modello non ha potuto rispondere»:
# - openai.APIError: connessione rifiutata, timeout, errori HTTP di LM Studio
#   (es. modello non caricato, richiesta oltre il contesto);
# - httpx.HTTPError: connessione interrotta a metà dello streaming.
ERRORI_MODELLO = (openai.APIError, httpx.HTTPError)


def testo_allergeni(allergeni: list[str]) -> str:
    """Elenco leggibile per il prompt: «arachidi, kiwi» (senza il prefisso «altro:»)."""
    if not allergeni:
        return NESSUN_ALLERGENE
    return ", ".join(a.removeprefix("altro:") for a in allergeni)


def crea_nodo_agente(modello):
    """Crea il nodo. `modello` deve avere già gli strumenti collegati (bind_tools)."""

    async def agente(stato: StatoAgente) -> dict:
        prompt = PROMPT_AGENTE.format(allergeni=testo_allergeni(stato.get("allergeni_utente", [])))
        iterazioni = stato.get("iterazioni", 0) + 1  # questa chiamata conta come un giro

        try:
            risposta = await modello.ainvoke([SystemMessage(prompt), *stato["messaggi"]])
        except ERRORI_MODELLO:
            return {"errore": "modello_non_raggiungibile", "iterazioni": iterazioni}

        return {"messaggi": [risposta], "iterazioni": iterazioni}

    return agente
