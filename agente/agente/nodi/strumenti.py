"""Nodo `strumenti`: esegue le chiamate agli strumenti chieste dal modello.

È scritto a mano (non il ToolNode di LangGraph) per due motivi:
1. emettere gli eventi `strumento_inizio` / `strumento_fine` per l'interfaccia;
2. distinguere gli errori: argomenti sbagliati → il modello può correggersi;
   server irraggiungibile → il turno si chiude con un errore.
"""

import json
import time
from collections.abc import Awaitable, Callable

from langchain_core.messages import ToolMessage
from langgraph.config import get_stream_writer

from agente.stato import StatoAgente
from condivisi.contratti import EventoStrumentoFine, EventoStrumentoInizio

# Funzione che esegue uno strumento: (nome, argomenti) → risultato JSON già decodificato.
Esecutore = Callable[[str, dict], Awaitable[dict]]


class ErroreArgomenti(Exception):
    """Chiamata sbagliata da parte del modello (argomenti non validi, strumento inesistente)."""


def crea_nodo_strumenti(esegui: Esecutore):
    """Crea il nodo a partire dalla funzione che parla con il server MCP."""

    async def strumenti(stato: StatoAgente) -> dict:
        writer = get_stream_writer()
        chiamate = stato["messaggi"][-1].tool_calls
        risposte: list[ToolMessage] = []

        for chiamata in chiamate:
            writer({
                "evento": "strumento_inizio",
                "dati": EventoStrumentoInizio(
                    id=chiamata["id"], nome=chiamata["name"], argomenti=chiamata["args"]
                ).model_dump(),
            })
            inizio = time.perf_counter()

            try:
                risultato = await esegui(chiamata["name"], chiamata["args"])
            except ErroreArgomenti as e:
                # Il modello ha sbagliato: glielo diciamo, così può riprovare.
                risultato = {"esito": "errore", "codice": "argomenti_non_validi", "messaggio": str(e)}
            except Exception:
                # Guasto tecnico (server MCP giù, ...): il turno non può continuare.
                writer({"evento": "strumento_fine", "dati": _dati_fine(chiamata, "strumento_non_disponibile", inizio)})
                return {"errore": "strumento_non_disponibile"}

            codice = None if risultato.get("esito") == "ok" else risultato.get("codice")
            writer({"evento": "strumento_fine", "dati": _dati_fine(chiamata, codice, inizio)})

            risposte.append(
                ToolMessage(
                    content=json.dumps(risultato, ensure_ascii=False),
                    tool_call_id=chiamata["id"],
                    name=chiamata["name"],
                )
            )

        return {"messaggi": risposte}

    return strumenti


def _dati_fine(chiamata: dict, codice_errore: str | None, inizio: float) -> dict:
    """Dati dell'evento `strumento_fine`: esito, eventuale codice d'errore e durata."""
    return EventoStrumentoFine(
        id=chiamata["id"],
        nome=chiamata["name"],
        esito="ok" if codice_errore is None else "errore",
        codice_errore=codice_errore,
        durata_ms=round((time.perf_counter() - inizio) * 1000),
    ).model_dump()
