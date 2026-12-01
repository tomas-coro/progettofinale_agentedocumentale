import uuid
from pathlib import Path
from typing import Annotated

from fastapi import Body, FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import backend, formati

BASE = Path(__file__).resolve().parent

app = FastAPI(title="Front-end assistente", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")

templates = Jinja2Templates(directory=BASE / "templates")
templates.env.filters["md"] = formati.markdown
templates.env.filters["quando"] = formati.quando
templates.env.filters["numero"] = formati.numero
templates.env.filters["righe_100g"] = formati.righe_100g
templates.env.filters["esito_allergene"] = formati.esito_allergene
templates.env.filters["url_sicuro"] = formati.url_sicuro
templates.env.filters["note"] = formati.note
templates.env.filters["verdetto"] = formati.verdetto

ESEMPI = [
    "Sono allergico alla frutta a guscio: quale biscotto posso comprare?",
    "Quanto zucchero è bene mangiare al giorno?",
    "Confronta lo yogurt bianco con quello alla frutta.",
]


def pagina(request: Request, nome: str, **contesto) -> HTMLResponse:
    return templates.TemplateResponse(request, nome, contesto)


@app.exception_handler(backend.BackendNonDisponibile)
async def backend_giu(request: Request, errore: backend.BackendNonDisponibile):
    if request.headers.get("HX-Request"):
        return HTMLResponse('<p class="disc">Servizio non raggiungibile. Riprova tra poco.</p>', status_code=503)
    return templates.TemplateResponse(request, "errore.html", {"titolo": "Servizio non raggiungibile",
        "testo": "Il back-end non risponde. Controlla che i servizi siano avviati e riprova."}, status_code=503)


@app.exception_handler(backend.NonTrovata)
async def non_trovata(request: Request, errore: backend.NonTrovata):
    return templates.TemplateResponse(request, "errore.html", {"titolo": "Conversazione non trovata",
        "testo": "La conversazione non esiste più, forse è stata eliminata."}, status_code=404)


@app.get("/", response_class=HTMLResponse)
async def inizio(request: Request):
    return pagina(request, "chat.html", conversazioni=await backend.elenco(), corrente=None, messaggi=[], esempi=ESEMPI, allergeni_utente=[])


@app.get("/c/{conv_id}", response_class=HTMLResponse)
async def conversazione(request: Request, conv_id: uuid.UUID):
    conv = await backend.leggi(conv_id)
    return pagina(request, "chat.html", conversazioni=await backend.elenco(), corrente=conv, messaggi=conv["messaggi"], esempi=ESEMPI,
                  allergeni_utente=conv.get("allergeni_utente") or [])


@app.get("/c/{conv_id}/ultimo", response_class=HTMLResponse)
async def ultimo_messaggio(request: Request, conv_id: uuid.UUID):
    conv = await backend.leggi(conv_id)
    if not conv["messaggi"]:
        return HTMLResponse("", status_code=204)
    return pagina(request, "_messaggio.html", m=conv["messaggi"][-1], allergeni_utente=conv.get("allergeni_utente") or [])


def solo_dizionari(valori) -> list[dict]:
    if not isinstance(valori, list) or not all(isinstance(v, dict) for v in valori):
        raise HTTPException(status_code=422, detail="Atteso un elenco di oggetti.")
    return valori


def corpo_con_elenco(corpo, chiave: str) -> list[dict]:
    if not isinstance(corpo, dict):
        raise HTTPException(status_code=422, detail="Atteso un oggetto.")
    return solo_dizionari(corpo.get(chiave, []))


@app.post("/render/fonti", response_class=HTMLResponse)
async def render_fonti(request: Request, corpo: Annotated[dict, Body()]):
    testo = corpo.get("testo", "")
    if not isinstance(testo, str):
        raise HTTPException(status_code=422, detail="Il testo deve essere una stringa.")
    return pagina(request, "_fonti.html", fonti=corpo_con_elenco(corpo, "fonti"), testo=testo)


@app.post("/render/schede", response_class=HTMLResponse)
async def render_schede(request: Request, corpo: Annotated[dict, Body()]):
    allergeni = corpo.get("allergeni_utente", [])
    if not isinstance(allergeni, list) or not all(isinstance(a, str) for a in allergeni):
        raise HTTPException(status_code=422, detail="allergeni_utente deve essere un elenco di stringhe.")
    return pagina(request, "_schede.html", schede=corpo_con_elenco(corpo, "schede"), allergeni_utente=allergeni)


@app.get("/sidebar", response_class=HTMLResponse)
async def sidebar(request: Request, corrente: uuid.UUID | None = None):
    return pagina(request, "_elenco.html", conversazioni=await backend.elenco(), corrente_id=str(corrente) if corrente else None)


@app.post("/c")
async def nuova_conversazione():
    conv = await backend.crea()
    return JSONResponse({"id": conv["id"]}, status_code=201)


@app.delete("/c/{conv_id}", response_class=HTMLResponse)
async def elimina(request: Request, conv_id: uuid.UUID):
    await backend.elimina(conv_id)
    corrente = request.headers.get("HX-Current-URL", "")
    if corrente.rstrip("/").endswith(f"/c/{conv_id}"):
        return Response(status_code=204, headers={"HX-Redirect": "/"})
    return pagina(request, "_elenco.html", conversazioni=await backend.elenco(), corrente_id=id_dall_url(corrente))


def id_dall_url(url: str) -> str | None:
    ultimo = url.rstrip("/").rsplit("/", 1)[-1]
    try:
        return str(uuid.UUID(ultimo))
    except ValueError:
        return None


@app.post("/c/{conv_id}/invia")
async def invia(conv_id: uuid.UUID, messaggio: str = Form(...)):
    return StreamingResponse(
        backend.invia_stream(conv_id, messaggio),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/stato", response_class=HTMLResponse)
async def stato(request: Request):
    dati = await backend.stato()
    non_ok = [k for k, v in dati.items() if v != "ok"]
    return pagina(request, "_stato.html", ok=not non_ok, non_ok=non_ok)
