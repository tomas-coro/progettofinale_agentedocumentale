import json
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
templates.env.globals["LIMITE_FISSATE"] = 10
templates.env.filters["scadenza"] = formati.scadenza
templates.env.filters["numero"] = formati.numero
templates.env.filters["righe_100g"] = formati.righe_100g
templates.env.filters["esito_allergene"] = formati.esito_allergene
templates.env.filters["url_sicuro"] = formati.url_sicuro
templates.env.filters["note"] = formati.note
templates.env.filters["nome_allergene"] = formati.nome_allergene
templates.env.globals["ALLERGENI_MENU"] = formati.ALLERGENI_MENU
templates.env.filters["verdetto"] = formati.verdetto
templates.env.filters["nome_allergene"] = formati.nome_allergene
templates.env.filters["evidenzia"] = formati.evidenzia
templates.env.filters["frammento"] = formati.frammento

ESEMPI = [
    {"tipo": "allergeni", "titolo": "Biscotti per celiaci", "domanda": "Sono celiaco: quali biscotti posso comprare?"},
    {"tipo": "linee", "titolo": "Quanto zucchero al giorno?", "domanda": "Quanto zucchero è bene mangiare al giorno?"},
    {"tipo": "confronto", "titolo": "Yogurt Bianco o alla Fragola", "domanda": "Confronta Yogurt Bianco e Yogurt alla Fragola."},
    {"tipo": "allergeni", "titolo": "Arachidi nel Muesli?", "domanda": "Ci sono tracce di arachidi nei Cereali Muesli Frutta Secca?"},
    {"tipo": "nutri", "titolo": "Il cereale con il voto migliore", "domanda": "Quale cereale ha il Nutri-Score migliore?"},
    {"tipo": "linee", "titolo": "Succo di Pesca: è frutta?", "domanda": "Il Succo di Pesca conta come una porzione di frutta?"},
    {"tipo": "confronto", "titolo": "Frollini Dorati o Leggeri", "domanda": "Confronta Frollini Dorati e Frollini Leggeri."},
    {"tipo": "allergeni", "titolo": "Cereali senza frutta a guscio", "domanda": "Quali cereali non hanno tracce di frutta a guscio?"},
    {"tipo": "linee", "titolo": "Quanta acqua bere ogni giorno?", "domanda": "Quanta acqua devo bere ogni giorno?"},
]
ETICHETTE_IDEE = {"allergeni": "Allergeni", "linee": "Linee guida", "confronto": "Confronto", "nutri": "Nutri-Score"}
templates.env.globals["ETICHETTE_IDEE"] = ETICHETTE_IDEE


def pagina(request: Request, nome: str, **contesto) -> HTMLResponse:
    return templates.TemplateResponse(request, nome, contesto)


def con_eventi(risposta: Response, **eventi) -> Response:
    risposta.headers["HX-Trigger"] = json.dumps(eventi)
    return risposta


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
    return pagina(request, "chat.html", conversazioni=await backend.elenco(), n_cestino=len(await backend.cestino()), corrente=None, messaggi=[], esempi=ESEMPI, allergeni_utente=[])


@app.get("/c/{conv_id}", response_class=HTMLResponse)
async def conversazione(request: Request, conv_id: uuid.UUID):
    conv = await backend.leggi(conv_id)
    return pagina(request, "chat.html", conversazioni=await backend.elenco(), n_cestino=len(await backend.cestino()), corrente=conv,
                  messaggi=conv["messaggi"], esempi=ESEMPI, allergeni_utente=conv.get("allergeni_utente") or [])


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


@app.post("/render/ricorda", response_class=HTMLResponse)
async def render_ricorda(request: Request, corpo: dict = Body(...)):
    try:
        allergeni = formati.allergeni_validi(corpo.get("allergeni_utente", []))
    except ValueError:
        raise HTTPException(status_code=422, detail="allergeni_utente deve essere un elenco di allergeni noti.")
    return pagina(request, "_ricorda.html", allergeni_utente=allergeni)


@app.put("/c/{conv_id}/allergeni", response_class=HTMLResponse)
async def imposta_allergeni(request: Request, conv_id: uuid.UUID, corpo: dict = Body(...)):
    try:
        allergeni = formati.allergeni_validi(corpo.get("allergeni", []))
    except ValueError:
        raise HTTPException(status_code=422, detail="allergeni deve essere un elenco di allergeni noti.")
    salvati = await backend.imposta_allergeni(conv_id, allergeni)
    return pagina(request, "_ricorda.html", allergeni_utente=salvati)


@app.get("/cerca", response_class=HTMLResponse)
async def cerca(request: Request, q: str = ""):
    testo = q.strip()
    if len(testo) < 2:
        return HTMLResponse("", status_code=204)
    return pagina(request, "_ricerca.html", q=testo, risultati=await backend.cerca(testo))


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
    era_aperta = corrente.rstrip("/").endswith(f"/c/{conv_id}")
    risposta = pagina(request, "_elenco.html", conversazioni=await backend.elenco(), corrente_id=None if era_aperta else id_dall_url(corrente))
    return con_eventi(
        risposta,
        toast={"testo": "Eliminata: resta nel cestino per 30 giorni", "annulla": str(conv_id)},
        cestino={"n": len(await backend.cestino()), "home": era_aperta},
    )


def elenco_id(testo: str) -> list[str]:
    try:
        ids = [str(uuid.UUID(p)) for p in testo.split(",") if p.strip()]
    except ValueError:
        raise HTTPException(status_code=422, detail="Identificatori non validi.")
    if not ids:
        raise HTTPException(status_code=422, detail="Nessuna conversazione indicata.")
    return ids


async def elenco_html(request: Request):
    return pagina(request, "_elenco.html", conversazioni=await backend.elenco(), corrente_id=id_dall_url(request.headers.get("HX-Current-URL", "")))


def fissate_in_ordine(conversazioni: list[dict]) -> list[str]:
    fissate = [c for c in conversazioni if c.get("fissata_il")]
    return [c["id"] for c in sorted(fissate, key=lambda c: c.get("posizione_fissata") or 0)]


@app.post("/c/{conv_id}/fissa", response_class=HTMLResponse)
async def fissa(request: Request, conv_id: uuid.UUID, fissata: bool):
    try:
        await backend.fissa(conv_id, fissata)
    except backend.Conflitto as errore:
        return con_eventi(await elenco_html(request), toast={"testo": str(errore), "errore": True})
    return con_eventi(await elenco_html(request), toast={"testo": "Conversazione fissata in alto" if fissata else "Rimossa dai fissati"})


@app.post("/c/{conv_id}/sposta", response_class=HTMLResponse)
async def sposta(request: Request, conv_id: uuid.UUID, verso: str):
    if verso not in ("su", "giu"):
        raise HTTPException(status_code=422, detail="Direzione non valida.")
    ordine = fissate_in_ordine(await backend.elenco())
    sid = str(conv_id)
    if sid in ordine:
        pos = ordine.index(sid)
        nuova = pos - 1 if verso == "su" else pos + 1
        if 0 <= nuova < len(ordine):
            ordine[pos], ordine[nuova] = ordine[nuova], ordine[pos]
            try:
                await backend.riordina_fissate(ordine)
            except backend.Conflitto:
                return con_eventi(await elenco_html(request), toast={"testo": "L'ordine è cambiato, riprova.", "errore": True})
    return await elenco_html(request)


@app.put("/c/fissate/ordine", response_class=HTMLResponse)
async def riordina(request: Request, ids: Annotated[str, Form()]):
    try:
        await backend.riordina_fissate(elenco_id(ids))
    except backend.Conflitto:
        return con_eventi(await elenco_html(request), toast={"testo": "L'ordine non è stato salvato: l'elenco è cambiato.", "errore": True})
    return await elenco_html(request)


@app.post("/c/{conv_id}/rinomina", response_class=HTMLResponse)
async def rinomina(request: Request, conv_id: uuid.UUID, titolo: Annotated[str, Form()]):
    titolo = titolo.strip()
    if not titolo:
        raise HTTPException(status_code=422, detail="Il titolo non può essere vuoto.")
    await backend.rinomina(conv_id, titolo[:120])
    return await elenco_html(request)


NOTA_LIMITE = "non è tornata tra le fissate: ce ne sono già 10"


@app.post("/c/{conv_id}/ripristina", response_class=HTMLResponse)
async def ripristina(request: Request, conv_id: uuid.UUID):
    era_fissata = any(c["id"] == str(conv_id) and c.get("fissata_il") for c in await backend.cestino())
    riga = await backend.ripristina(conv_id)
    testo = "Conversazione ripristinata"
    if era_fissata and not riga.get("fissata_il"):
        testo += f", ma {NOTA_LIMITE}"
    return con_eventi(await elenco_html(request), toast={"testo": testo}, cestino={"n": len(await backend.cestino())})


@app.post("/cestino/ripristina", response_class=HTMLResponse)
async def ripristina_molte(request: Request, ids: Annotated[str, Form()]):
    lista = elenco_id(ids)
    fissate_prima = {c["id"] for c in await backend.cestino() if c.get("fissata_il") and c["id"] in lista}
    n = await backend.ripristina_molte(lista)
    dopo = {c["id"]: c for c in await backend.elenco()}
    perse = [i for i in fissate_prima if i in dopo and not dopo[i].get("fissata_il")]
    testo = "1 conversazione ripristinata" if n == 1 else f"{n} conversazioni ripristinate"
    if perse:
        testo += f". {len(perse)} non {'è tornata' if len(perse) == 1 else 'sono tornate'} tra le fissate: il limite è 10"
    return con_eventi(await elenco_html(request), toast={"testo": testo}, cestino={"n": len(await backend.cestino())})


@app.post("/cestino/elimina")
async def elimina_molte(ids: Annotated[str, Form()]):
    n = await backend.elimina_molte(elenco_id(ids))
    testo = "1 conversazione eliminata per sempre" if n == 1 else f"{n} conversazioni eliminate per sempre"
    return con_eventi(Response(status_code=204), toast={"testo": testo}, cestino={"n": len(await backend.cestino())})


@app.delete("/c/{conv_id}/definitiva")
async def elimina_definitiva(conv_id: uuid.UUID):
    await backend.elimina_definitiva(conv_id)
    return con_eventi(
        Response(status_code=204),
        toast={"testo": "Eliminata per sempre"},
        cestino={"n": len(await backend.cestino())},
    )


@app.get("/cestino", response_class=HTMLResponse)
async def cestino(request: Request):
    return pagina(request, "_cestino.html", voci=await backend.cestino())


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
