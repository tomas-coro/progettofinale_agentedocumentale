"""API HTTP dell'agente (FastAPI).

- POST /chat   → risposta in streaming con Server-Sent Events (SSE);
- GET  /salute → stato dell'agente, del modello e del server MCP.

Ogni evento SSE ha la forma:
    event: <nome>
    data: <JSON>
    (riga vuota)
I nomi e i campi degli eventi sono quelli di condivisi/contratti.py.

Avvio: uvicorn agente.api:app --port 8001
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import BaseModel

from agente.client_mcp import carica_esecutore
from agente.config import Impostazioni
from agente.grafo import costruisci_grafo
from agente.istruzioni import AVVISO_ERRORE_ALLERGENI, MESSAGGI_ERRORE, PROMPT_AGENTE
from agente.modello import crea_modelli
from agente.nodi.taglio_cronologia import stima_token
from condivisi.contratti import (
    NOMI_EVENTI,
    EventoErrore,
    EventoFine,
    EventoFonti,
    EventoStrumentoFine,
    EventoStrumentoInizio,
    EventoToken,
    RichiestaChat,
)

log = logging.getLogger("agente")

# Dal nome dell'evento personalizzato emesso dai nodi al modello Pydantic del contratto.
EVENTI_DEI_NODI: dict[str, type[BaseModel]] = {
    "strumento_inizio": EventoStrumentoInizio,
    "strumento_fine": EventoStrumentoFine,
    "token": EventoToken,
}


def formatta_sse(evento: BaseModel) -> str:
    """Trasforma un evento del contratto nel testo SSE."""
    return f"event: {NOMI_EVENTI[type(evento)]}\ndata: {evento.model_dump_json()}\n\n"


def stato_iniziale(richiesta: RichiestaChat) -> dict:
    """Converte la richiesta HTTP nello stato di partenza del grafo."""
    messaggi = [
        HumanMessage(m.contenuto) if m.ruolo == "utente" else AIMessage(m.contenuto) for m in richiesta.messaggi
    ]
    return {
        "messaggi": messaggi,
        "allergeni_utente": richiesta.allergeni_utente,
        "prodotti_recenti": [p.model_dump() for p in richiesta.prodotti_recenti],
        # Questi campi valgono solo per il turno: ripartono sempre da zero.
        "iterazioni": 0,
        "fonti": [],
        "schede_prodotto": [],
        "avvisi": [],
        "errore": None,
    }


def evento_errore(codice: str, stato: dict, testo_inviato: bool) -> EventoErrore:
    """Evento finale di errore, con i campi persistenti per non perdere gli allergeni."""
    messaggio = MESSAGGI_ERRORE[codice]
    # Se una parte della risposta è già sullo schermo, avvisiamo che gli allergeni non sono verificati.
    if testo_inviato and stato.get("allergeni_utente"):
        messaggio += " " + AVVISO_ERRORE_ALLERGENI
    return EventoErrore(
        codice=codice,
        messaggio=messaggio,
        allergeni_utente=stato.get("allergeni_utente", []),
        prodotti_recenti=stato.get("prodotti_recenti", []),
    )


async def genera_eventi(grafo, richiesta: RichiestaChat) -> AsyncIterator[str]:
    """Esegue il grafo e produce gli eventi SSE uno alla volta."""
    stato = stato_iniziale(richiesta)
    if grafo is None:
        # Il server MCP non era raggiungibile: senza strumenti non possiamo rispondere.
        yield formatta_sse(evento_errore("strumento_non_disponibile", stato, testo_inviato=False))
        return

    testi: list[str] = []  # tutti i token inviati, per ricostruire il testo completo
    try:
        async for modo, dati in grafo.astream(stato, stream_mode=["messages", "custom", "values"]):
            if modo == "messages":
                # Pezzi di testo del modello: inoltriamo solo quelli del nodo agente
                # (il router produce JSON interno che l'utente non deve vedere).
                pezzo, metadati = dati
                if metadati.get("langgraph_node") == "agente" and isinstance(pezzo.content, str) and pezzo.content:
                    testi.append(pezzo.content)
                    yield formatta_sse(EventoToken(testo=pezzo.content))
            elif modo == "custom":
                # Eventi emessi dai nodi con get_stream_writer().
                evento = EVENTI_DEI_NODI[dati["evento"]](**dati["dati"])
                if isinstance(evento, EventoToken):
                    testi.append(evento.testo)
                yield formatta_sse(evento)
            else:  # "values": lo stato completo dopo ogni passo, teniamo l'ultimo
                stato = dati
    except Exception:
        log.exception("errore imprevisto durante lo stream")
        yield formatta_sse(evento_errore("errore_interno", stato, testo_inviato=bool(testi)))
        return

    if stato.get("errore"):
        yield formatta_sse(evento_errore(stato["errore"], stato, testo_inviato=bool(testi)))
        return

    yield formatta_sse(EventoFonti(fonti=stato.get("fonti", [])))
    yield formatta_sse(
        EventoFine(
            testo_completo="".join(testi),
            allergeni_utente=stato.get("allergeni_utente", []),
            prodotti_recenti=stato.get("prodotti_recenti", []),
            schede_prodotto=stato.get("schede_prodotto", []),
            avvisi=stato.get("avvisi", []),
        )
    )


def crea_app(grafo, controlla_salute: Callable[[], Awaitable[dict]], lifespan=None) -> FastAPI:
    """Crea l'applicazione. Nei test si passa un grafo con modelli finti."""
    app = FastAPI(title="Agente spesa consapevole", lifespan=lifespan)
    app.state.grafo = grafo
    app.state.controlla_salute = controlla_salute
    app.state.prepara_grafo = None  # in produzione: riprova a collegarsi se il grafo manca

    @app.post("/chat")
    async def chat(richiesta: RichiestaChat, request: Request) -> StreamingResponse:
        # FastAPI ha già validato il corpo: se non è valido ha risposto 422.
        stato_app = request.app.state
        if stato_app.grafo is None and stato_app.prepara_grafo is not None:
            try:
                stato_app.grafo = await stato_app.prepara_grafo()
            except Exception:
                log.warning("server MCP ancora non raggiungibile")
        return StreamingResponse(
            genera_eventi(stato_app.grafo, richiesta),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/salute")
    async def salute(request: Request) -> dict:
        return {"agente": "ok", **(await request.app.state.controlla_salute())}

    return app


# ---------------------------------------------------------------------------
# Applicazione di produzione (LM Studio e server MCP veri)
# ---------------------------------------------------------------------------


async def prepara_grafo(imp: Impostazioni):
    """Collega server MCP e modello e costruisce il grafo."""
    strumenti, esegui = await carica_esecutore(imp.mcp_url, imp.mcp_tentativi_extra, imp.mcp_pausa_s)
    modello_agente, modello_router = crea_modelli(imp, strumenti)
    # Token sempre occupati: prompt di sistema e descrizioni degli strumenti.
    schemi = json.dumps([convert_to_openai_tool(s) for s in strumenti], ensure_ascii=False)
    token_fissi = stima_token(PROMPT_AGENTE) + stima_token(schemi)
    return costruisci_grafo(modello_agente, modello_router, esegui, imp, token_fissi)


def crea_controllo_salute(imp: Impostazioni) -> Callable[[], Awaitable[dict]]:
    """Controlla LM Studio (elenco modelli) e il server MCP (elenco strumenti), timeout 3 s."""

    async def controlla() -> dict:
        try:
            async with httpx.AsyncClient(timeout=3) as client:
                (await client.get(f"{imp.lmstudio_base_url}/models")).raise_for_status()
            modello = "ok"
        except Exception:
            modello = "non_raggiungibile"
        try:
            await asyncio.wait_for(carica_esecutore(imp.mcp_url), timeout=3)
            mcp = "ok"
        except Exception:
            mcp = "non_raggiungibile"
        return {"modello": modello, "mcp": mcp}

    return controlla


@asynccontextmanager
async def lifespan(app: FastAPI):
    """All'avvio: prova a collegarsi al server MCP ogni 2 s, per al massimo 30 s."""
    imp = Impostazioni()
    app.state.controlla_salute = crea_controllo_salute(imp)
    app.state.prepara_grafo = lambda: prepara_grafo(imp)
    for _ in range(15):
        try:
            app.state.grafo = await prepara_grafo(imp)
            break
        except Exception:
            log.warning("server MCP non raggiungibile, riprovo tra 2 s")
            await asyncio.sleep(2)
    else:
        # Si parte comunque: /chat riproverà a ogni richiesta, e intanto risponde con un errore.
        log.error("server MCP non raggiungibile dopo 30 s: avvio senza strumenti")
    yield


app = crea_app(None, crea_controllo_salute(Impostazioni()), lifespan=lifespan)
