import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import Response, StreamingResponse

from . import agente, config
from .modelli import Conversazione, ConversazioneRiga, NuovoMessaggio, Rinomina
from .repository import Repository, RepositoryPostgres

SCHEMA = Path(__file__).resolve().parent.parent / "schema.sql"


@asynccontextmanager
async def ciclo_vita(app: FastAPI):
    if not hasattr(app.state, "repo"):
        if not config.DATABASE_URL:
            raise RuntimeError("DATABASE_URL non impostata: copia .env.example in .env")
        app.state.repo = RepositoryPostgres(config.DATABASE_URL, SCHEMA)
    await app.state.repo.avvia()
    yield
    await app.state.repo.chiudi()


app = FastAPI(title="Back-end assistente", lifespan=ciclo_vita)


def repo(request: Request) -> Repository:
    return request.app.state.repo


def url_agente(request: Request) -> str:
    return getattr(request.app.state, "agente_url", config.AGENTE_URL)


async def conversazione_o_404(r: Repository, conv_id: uuid.UUID) -> dict:
    conv = await r.leggi(conv_id)
    if conv is None:
        raise HTTPException(404, "Conversazione non trovata")
    return conv


@app.post("/api/chat", response_model=ConversazioneRiga, status_code=201)
async def crea(r: Repository = Depends(repo)):
    return await r.crea_conversazione()


@app.get("/api/chat", response_model=list[ConversazioneRiga])
async def elenco(r: Repository = Depends(repo)):
    return await r.elenco()


@app.get("/api/chat/{conv_id}", response_model=Conversazione)
async def leggi(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    return await conversazione_o_404(r, conv_id)


@app.patch("/api/chat/{conv_id}", response_model=ConversazioneRiga)
async def rinomina(conv_id: uuid.UUID, corpo: Rinomina, r: Repository = Depends(repo)):
    if not await r.rinomina(conv_id, corpo.titolo.strip()):
        raise HTTPException(404, "Conversazione non trovata")
    return await conversazione_o_404(r, conv_id)


@app.delete("/api/chat/{conv_id}", status_code=204)
async def elimina(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    if not await r.elimina(conv_id):
        raise HTTPException(404, "Conversazione non trovata")
    return Response(status_code=204)


def evento_sse(nome: str, dati: dict) -> bytes:
    return f"event: {nome}\ndata: {json.dumps(dati, ensure_ascii=False)}\n\n".encode()


def cronologia_per_agente(messaggi: list[dict]) -> list[dict]:
    return [
        {"ruolo": m["ruolo"], "contenuto": m["contenuto"]}
        for m in messaggi
        if not m["errore"]
    ]


@app.post("/api/chat/{conv_id}/messaggi")
async def invia(
    conv_id: uuid.UUID,
    corpo: NuovoMessaggio,
    request: Request,
    r: Repository = Depends(repo),
):
    conv = await conversazione_o_404(r, conv_id)
    testo = corpo.messaggio.strip()
    if not testo:
        raise HTTPException(422, "Il messaggio è vuoto")
    richiesta = {
        "messaggio": testo,
        "cronologia": cronologia_per_agente(conv["messaggi"]),
        "riassunto": conv["riassunto"],
        "allergeni_utente": conv["allergeni_utente"],
    }
    await r.aggiungi_messaggio(conv_id, "utente", testo)
    return StreamingResponse(
        flusso(r, conv_id, url_agente(request), richiesta),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def flusso(r: Repository, conv_id: uuid.UUID, agente_url: str, richiesta: dict) -> AsyncIterator[bytes]:
    token: list[str] = []
    fonti: list = []
    schede: list = []
    fine: dict | None = None
    errore: dict | None = None
    try:
        async for nome, dati in agente.chiedi_stream(agente_url, richiesta):
            if nome == "token":
                token.append(dati.get("testo", ""))
            elif nome == "fonti":
                fonti = dati if isinstance(dati, list) else dati.get("fonti", [])
            elif nome == "schede_prodotto":
                schede = dati if isinstance(dati, list) else dati.get("schede_prodotto", [])
            elif nome == "fine":
                fine = dati
            elif nome == "errore":
                errore = dati
            yield evento_sse(nome, dati)
            if nome in ("fine", "errore"):
                break
        if fine is None and errore is None:
            errore = {"codice": "flusso_interrotto", "messaggio": "L'agente ha chiuso il flusso senza concludere."}
            yield evento_sse("errore", errore)
    except asyncio.CancelledError:
        await asyncio.shield(_salva(r, conv_id, token, fonti, schede, fine, {"codice": "interrotto", "messaggio": "Risposta interrotta."}))
        raise
    await _salva(r, conv_id, token, fonti, schede, fine, errore)


async def _salva(r, conv_id, token, fonti, schede, fine, errore) -> None:
    if errore is not None:
        await r.aggiungi_messaggio(conv_id, "assistente", errore["messaggio"], errore=True)
        return
    await r.aggiungi_messaggio(
        conv_id,
        "assistente",
        "".join(token),
        fonti=fonti,
        strumenti=fine.get("strumenti_usati", []),
        schede_prodotto=schede,
    )
    if "riassunto" in fine:
        await r.imposta_riassunto(conv_id, fine["riassunto"])
    allergeni = fine.get("allergeni_utente")
    if isinstance(allergeni, list) and all(isinstance(a, str) for a in allergeni):
        await r.imposta_allergeni(conv_id, allergeni)


@app.get("/api/stato")
async def stato(request: Request, r: Repository = Depends(repo)):
    risposta_agente = await agente.stato_agente(url_agente(request))
    return {
        "backend": "ok",
        "database": "ok" if await r.verifica() else "non_disponibile",
        **risposta_agente,
    }
