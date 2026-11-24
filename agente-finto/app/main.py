import asyncio
import json

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

app = FastAPI(title="Agente finto")

PAUSA_TOKEN = 0.03

FONTE = {
    "id": "lg-03.2",
    "documento": "Linee guida per una sana alimentazione, rev. 2018 (esempio)",
    "direttiva": "Dolci",
    "sezione": "Quanto zucchero",
    "pagina": 41,
    "url": None,
}

SCHEDA = {
    "codice_a_barre": "8000000000001",
    "nome": "Biscotti integrali (esempio)",
    "marca": "Marca di esempio",
    "nutriscore": "B",
    "per_100g": {"energia_kcal": 430, "grassi": 15.0, "zuccheri": 18.0, "sale": 0.6},
    "allergeni": [
        {"nome": "frutta a guscio", "esito": "assente"},
        {"nome": "glutine", "esito": "contiene"},
        {"nome": "latte", "esito": "non_verificabile"},
    ],
}


class Messaggio(BaseModel):
    ruolo: str
    contenuto: str


class Richiesta(BaseModel):
    messaggio: str
    cronologia: list[Messaggio] = []
    riassunto: str | None = None
    allergeni_utente: list[str] = []


ALLERGENI_NOTI = {
    "frutta a guscio": ("guscio", "noci", "mandorle"),
    "glutine": ("glutine", "celiac"),
    "latte": ("latte", "lattosio"),
    "uova": ("uova", "uovo"),
}
PAROLE_RITIRO = ("non sono più allergic", "non sono piu allergic", "non evitare più", "non evitare piu")


def aggiorna_allergeni(richiesta: Richiesta) -> list[str]:
    testo = richiesta.messaggio.lower()
    ritiro = any(p in testo for p in PAROLE_RITIRO)
    dichiarati = list(richiesta.allergeni_utente)
    for nome, parole_chiave in ALLERGENI_NOTI.items():
        if not any(p in testo for p in parole_chiave):
            continue
        if ritiro:
            dichiarati = [a for a in dichiarati if a != nome]
        elif ("allergic" in testo or "intolleran" in testo or "celiac" in testo) and nome not in dichiarati:
            dichiarati.append(nome)
    return dichiarati


def prepara(richiesta: Richiesta) -> dict:
    testo = richiesta.messaggio.lower()
    allergeni_utente = aggiorna_allergeni(richiesta)
    if "errore" in testo:
        return {"errore": {"codice": "modello_non_raggiungibile", "messaggio": "Risposta simulata: il modello non è raggiungibile."}}
    if any(p in testo for p in ("allerg", "guscio", "glutine", "biscott")):
        strumenti = [
            {"nome": "cerca_prodotto", "argomenti": {"query": richiesta.messaggio}, "esito": "ok", "durata_ms": 180},
            {"nome": "verifica_allergeni", "argomenti": {"codice_a_barre": SCHEDA["codice_a_barre"], "allergeni": ["frutta a guscio"]}, "esito": "ok", "durata_ms": 412},
        ]
        risposta = (
            "Risposta **simulata**. Il prodotto di esempio non contiene frutta a guscio, ma contiene glutine. "
            "Per il latte i dati non bastano: risulta **non verificabile**, non assente. [lg-03.2]"
        )
        return {"risposta": risposta, "fonti": [FONTE], "strumenti": strumenti, "schede": [SCHEDA], "allergeni_utente": allergeni_utente}
    strumenti = [{"nome": "cerca_linee_guida", "argomenti": {"query": richiesta.messaggio}, "esito": "ok", "durata_ms": 230}]
    risposta = (
        "Risposta **simulata** dall'agente finto. Le linee guida consigliano di limitare gli zuccheri semplici "
        "e preferire alimenti poco trasformati. [lg-03.2]\n\n- Frutta e verdura ogni giorno\n- Dolci con moderazione"
    )
    return {"risposta": risposta, "fonti": [FONTE], "strumenti": strumenti, "schede": [], "allergeni_utente": allergeni_utente}


def parole(testo: str) -> list[str]:
    pezzi = testo.split(" ")
    return [p + (" " if i < len(pezzi) - 1 else "") for i, p in enumerate(pezzi)]


def sse(nome: str, dati) -> str:
    return f"event: {nome}\ndata: {json.dumps(dati, ensure_ascii=False)}\n\n"


@app.post("/chat")
async def chat(richiesta: Richiesta):
    esito = prepara(richiesta)
    if "errore" in esito:
        return {"risposta": esito["errore"]["messaggio"], "fonti": [], "strumenti_usati": [], "schede_prodotto": [], "riassunto": richiesta.riassunto, "allergeni_utente": richiesta.allergeni_utente}
    return {
        "risposta": esito["risposta"],
        "fonti": esito["fonti"],
        "strumenti_usati": esito["strumenti"],
        "schede_prodotto": esito["schede"],
        "riassunto": richiesta.riassunto,
        "allergeni_utente": esito["allergeni_utente"],
    }


@app.post("/chat/stream")
async def chat_stream(richiesta: Richiesta):
    async def genera():
        esito = prepara(richiesta)
        await asyncio.sleep(0.2)
        if "errore" in esito:
            yield sse("errore", esito["errore"])
            return
        for s in esito["strumenti"]:
            yield sse("strumento_inizio", {"nome": s["nome"], "argomenti": s["argomenti"]})
            await asyncio.sleep(0.3)
            yield sse("strumento_fine", {"nome": s["nome"], "esito": s["esito"], "durata_ms": s["durata_ms"]})
        for p in parole(esito["risposta"]):
            yield sse("token", {"testo": p})
            await asyncio.sleep(PAUSA_TOKEN)
        yield sse("fonti", esito["fonti"])
        if esito["schede"]:
            yield sse("schede_prodotto", esito["schede"])
        yield sse("fine", {"strumenti_usati": esito["strumenti"], "riassunto": richiesta.riassunto, "allergeni_utente": esito["allergeni_utente"]})

    return StreamingResponse(genera(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/stato")
async def stato():
    return {"agente": "ok", "modello": "ok", "mcp": "ok", "ricerca": "ok"}
