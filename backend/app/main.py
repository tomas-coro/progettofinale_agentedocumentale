import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from datetime import timedelta
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse

from . import agente, config
from .modelli import AllergeniUtente, Conversazione, ConversazioneCestino, ConversazioneRiga, ElencoId, Modifica, NuovoMessaggio, OrdineFissate, RisultatoRicerca
from .repository import GIORNI_CESTINO, LIMITE_FISSATE, LimiteFissate, OrdineNonValido, Repository, RepositoryPostgres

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


@app.get("/api/chat/cestino", response_model=list[ConversazioneCestino])
async def cestino(r: Repository = Depends(repo)):
    return [
        {**c, "scade_il": c["eliminata_il"] + timedelta(days=GIORNI_CESTINO)}
        for c in await r.cestino()
    ]


@app.get("/api/chat/cerca", response_model=list[RisultatoRicerca])
async def cerca(q: str = Query(min_length=2, max_length=100), r: Repository = Depends(repo)):
    testo = q.strip()
    if len(testo) < 2:
        raise HTTPException(status_code=422, detail="Scrivi almeno 2 lettere")
    return await r.cerca(testo)


@app.put("/api/chat/fissate/ordine", status_code=204)
async def riordina_fissate(corpo: OrdineFissate, r: Repository = Depends(repo)):
    try:
        await r.riordina_fissate(corpo.ids)
    except OrdineNonValido:
        raise HTTPException(409, "L'elenco non coincide con le conversazioni fissate")
    return Response(status_code=204)


@app.post("/api/chat/cestino/ripristina")
async def ripristina_molte(corpo: ElencoId, r: Repository = Depends(repo)):
    return {"eseguite": sum([await r.ripristina(i) for i in dict.fromkeys(corpo.ids)])}


@app.post("/api/chat/cestino/elimina")
async def elimina_molte(corpo: ElencoId, r: Repository = Depends(repo)):
    return {"eseguite": sum([await r.elimina_definitiva(i) for i in dict.fromkeys(corpo.ids)])}


@app.get("/api/chat/{conv_id}", response_model=Conversazione)
async def leggi(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    return await conversazione_o_404(r, conv_id)


@app.patch("/api/chat/{conv_id}", response_model=ConversazioneRiga)
async def modifica(conv_id: uuid.UUID, corpo: Modifica, r: Repository = Depends(repo)):
    await conversazione_o_404(r, conv_id)
    if corpo.titolo is not None:
        titolo = corpo.titolo.strip()
        if not titolo:
            raise HTTPException(422, "Il titolo non può essere vuoto")
        await r.rinomina(conv_id, titolo)
    if corpo.fissata is not None:
        try:
            await r.imposta_fissata(conv_id, corpo.fissata)
        except LimiteFissate:
            raise HTTPException(409, f"Puoi fissare al massimo {LIMITE_FISSATE} conversazioni")
    return await conversazione_o_404(r, conv_id)


@app.put("/api/chat/{conv_id}/allergeni", response_model=AllergeniUtente)
async def imposta_allergeni(conv_id: uuid.UUID, corpo: AllergeniUtente, r: Repository = Depends(repo)):
    await conversazione_o_404(r, conv_id)
    await r.imposta_allergeni(conv_id, corpo.allergeni)
    return corpo


@app.delete("/api/chat/{conv_id}", status_code=204)
async def elimina(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    if not await r.elimina(conv_id):
        raise HTTPException(404, "Conversazione non trovata")
    return Response(status_code=204)


@app.post("/api/chat/{conv_id}/ripristina", response_model=ConversazioneRiga)
async def ripristina(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    if not await r.ripristina(conv_id):
        raise HTTPException(404, "Conversazione non presente nel cestino")
    return await conversazione_o_404(r, conv_id)


@app.delete("/api/chat/{conv_id}/definitiva", status_code=204)
async def elimina_definitiva(conv_id: uuid.UUID, r: Repository = Depends(repo)):
    if not await r.elimina_definitiva(conv_id):
        raise HTTPException(404, "Conversazione non presente nel cestino")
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
        "messaggi": cronologia_per_agente(conv["messaggi"]) + [{"ruolo": "utente", "contenuto": testo}],
        "allergeni_utente": conv["allergeni_utente"],
        "prodotti_recenti": conv["prodotti_recenti"],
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
    strumenti: dict[str, dict] = {}
    fine: dict | None = None
    errore: dict | None = None
    try:
        async for nome, dati in agente.chiedi_stream(agente_url, richiesta):
            if nome == "token":
                token.append(dati.get("testo", ""))
            elif nome == "fonti":
                fonti = dati.get("fonti", [])
            elif nome == "strumento_inizio":
                strumenti[dati["id"]] = {"nome": dati["nome"], "argomenti": dati["argomenti"]}
            elif nome == "strumento_fine":
                strumenti.setdefault(dati["id"], {"nome": dati["nome"], "argomenti": {}}).update(
                    esito=dati["esito"], codice_errore=dati.get("codice_errore"), durata_ms=dati["durata_ms"]
                )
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
        await asyncio.shield(_salva(r, conv_id, token, fonti, list(strumenti.values()), fine, {"codice": "interrotto", "messaggio": "Risposta interrotta."}))
        raise
    await _salva(r, conv_id, token, fonti, list(strumenti.values()), fine, errore)


async def _salva_persistenti(r: Repository, conv_id: uuid.UUID, dati: dict) -> None:
    allergeni = dati.get("allergeni_utente")
    if isinstance(allergeni, list) and all(isinstance(a, str) for a in allergeni):
        await r.imposta_allergeni(conv_id, allergeni)
    prodotti = dati.get("prodotti_recenti")
    if isinstance(prodotti, list) and all(
        isinstance(p, dict) and isinstance(p.get("codice_a_barre"), str) and isinstance(p.get("nome"), str)
        for p in prodotti
    ):
        await r.imposta_prodotti_recenti(conv_id, prodotti)


async def _salva(r, conv_id, token, fonti, strumenti, fine, errore) -> None:
    if errore is not None:
        await r.aggiungi_messaggio(conv_id, "assistente", errore["messaggio"], errore=True)
        await _salva_persistenti(r, conv_id, errore)
        return
    testo = fine["testo_completo"] if isinstance(fine.get("testo_completo"), str) else "".join(token)
    schede = fine.get("schede_prodotto")
    await r.aggiungi_messaggio(
        conv_id,
        "assistente",
        testo,
        fonti=fonti,
        strumenti=strumenti,
        schede_prodotto=schede if isinstance(schede, list) else [],
    )
    await _salva_persistenti(r, conv_id, fine)


@app.get("/api/stato")
async def stato(request: Request, r: Repository = Depends(repo)):
    risposta_agente = await agente.stato_agente(url_agente(request))
    return {
        "backend": "ok",
        "database": "ok" if await r.verifica() else "non_disponibile",
        **risposta_agente,
    }
