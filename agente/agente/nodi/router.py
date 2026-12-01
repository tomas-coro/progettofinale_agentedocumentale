"""Nodo `router`: decide se la domanda è in ambito e cattura gli allergeni dichiarati.

Usa il modello con output strutturato (JSON schema). Se la risposta non è un
JSON valido non blocchiamo l'utente: la domanda viene trattata come in ambito.
"""

import json
from typing import Literal

import openai
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from pydantic import BaseModel

from agente.istruzioni import PROMPT_ROUTER
from agente.stato import StatoAgente
from condivisi.contratti import ALLERGENI_CANONICI

# I 14 nomi canonici come tipo: nello schema JSON diventano un "enum".
NomeAllergene = Literal[ALLERGENI_CANONICI]  # type: ignore[valid-type]


class DecisioneRouter(BaseModel):
    """Risposta attesa dal modello."""

    ambito: Literal["in_ambito", "fuori_ambito", "medico"]
    allergeni_nuovi: list[NomeAllergene]
    allergeni_altri: list[str]


# Formato di risposta passato a LM Studio (API compatibile OpenAI).
FORMATO_RISPOSTA = {
    "type": "json_schema",
    "json_schema": {"name": "decisione_router", "schema": DecisioneRouter.model_json_schema()},
}


def _ultimi_messaggi(messaggi: list[BaseMessage]) -> list[BaseMessage]:
    """L'ultimo messaggio dell'utente più i due precedenti (per capire risposte come «sì, quello»)."""
    indici_utente = [i for i, m in enumerate(messaggi) if isinstance(m, HumanMessage)]
    if not indici_utente:
        return []
    ultimo = indici_utente[-1]
    return messaggi[max(0, ultimo - 2) : ultimo + 1]


def _leggi_decisione(testo: str) -> DecisioneRouter:
    """Interpreta il JSON del modello senza mai perdere un allergene valido.

    Se il modello mette un nome non canonico tra gli `allergeni_nuovi`, invece di
    scartare tutta la risposta lo spostiamo tra gli `allergeni_altri`.
    Se il JSON è illeggibile → in ambito, nessun allergene.
    """
    pulito = testo.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    try:
        dati = json.loads(pulito)
    except json.JSONDecodeError:
        dati = None
    if not isinstance(dati, dict):
        return DecisioneRouter(ambito="in_ambito", allergeni_nuovi=[], allergeni_altri=[])

    ambito = dati.get("ambito")
    if ambito not in ("in_ambito", "fuori_ambito", "medico"):
        ambito = "in_ambito"  # nel dubbio, in ambito

    nuovi, altri = [], []
    for a in _lista_di_testi(dati.get("allergeni_nuovi")):
        nome = a.strip().lower().replace(" ", "_")
        (nuovi if nome in ALLERGENI_CANONICI else altri).append(a)
    for a in _lista_di_testi(dati.get("allergeni_altri")):
        nome = a.strip().lower().replace(" ", "_")
        # Se il modello ha messo un canonico tra gli «altri», lo riportiamo al posto giusto.
        (nuovi if nome in ALLERGENI_CANONICI else altri).append(a)

    return DecisioneRouter(
        ambito=ambito,
        allergeni_nuovi=[a.strip().lower().replace(" ", "_") for a in nuovi],
        allergeni_altri=altri,
    )


def _lista_di_testi(valore) -> list[str]:
    """Tiene solo le stringhe non vuote di una lista (il modello potrebbe sbagliare tipo)."""
    if not isinstance(valore, list):
        return []
    return [v for v in valore if isinstance(v, str) and v.strip()]


def crea_nodo_router(modello):
    """Crea il nodo router a partire dal modello linguistico."""
    modello_json = modello.bind(response_format=FORMATO_RISPOSTA)

    async def router(stato: StatoAgente) -> dict:
        richiesta = [SystemMessage(PROMPT_ROUTER), *_ultimi_messaggi(stato["messaggi"])]
        try:
            risposta = await modello_json.ainvoke(richiesta)
        except (openai.APIConnectionError, openai.APITimeoutError):
            return {"errore": "modello_non_raggiungibile"}

        testo = risposta.content if isinstance(risposta.content, str) else ""
        decisione = _leggi_decisione(testo)

        # Gli allergeni fuori dai 14 vengono salvati con il prefisso «altro:».
        altri = [f"altro:{a.strip().lower()}" for a in decisione.allergeni_altri]
        return {
            "ambito": decisione.ambito,
            # Il reducer unisci_allergeni li aggiunge a quelli già noti.
            "allergeni_utente": decisione.allergeni_nuovi + altri,
        }

    return router
