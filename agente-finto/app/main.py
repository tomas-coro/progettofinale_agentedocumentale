import asyncio
import json

from condivisi.contratti import (
    NOMI_EVENTI,
    EsitoAllergene,
    EventoErrore,
    EventoFine,
    EventoFonti,
    EventoStrumentoFine,
    EventoStrumentoInizio,
    EventoToken,
    Fonte,
    ProdottoRecente,
    RichiestaChat,
    SchedaProdotto,
    ValoriNutrizionali,
)
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI(title="Agente finto")

PAUSA_TOKEN = 0.03

FONTE = Fonte(
    direttiva=6,
    titolo_direttiva="Zuccheri, dolci e bevande zuccherate: meno è meglio",
    sezione="Dolci (esempio)",
    pagina=84,
)

CITAZIONE = f"[Direttiva {FONTE.direttiva}, p. {FONTE.pagina}]"

PRODOTTO = ProdottoRecente(codice_a_barre="0000000000001", nome="Biscotti integrali (esempio)")

ESITI_ESEMPIO = {
    "glutine": ("presente", "allergens_tags", "en:gluten presente negli allergeni dichiarati"),
    "latte": ("tracce", "traces_tags", "en:milk presente nelle tracce"),
}

PAROLE_ALLERGENI = {
    "frutta_a_guscio": ("guscio", "noci", "mandorle", "nocciol"),
    "glutine": ("glutine", "celiac"),
    "latte": ("latte", "lattosio"),
    "uova": ("uova", "uovo"),
    "arachidi": ("arachid",),
}
PAROLE_DICHIARAZIONE = ("allergic", "intolleran", "celiac")
PAROLE_RITIRO = ("non sono più allergic", "non sono piu allergic", "non evitare più", "non evitare piu")


def aggiorna_allergeni(richiesta: RichiestaChat) -> list[str]:
    testo = richiesta.messaggi[-1].contenuto.lower()
    ritiro = any(p in testo for p in PAROLE_RITIRO)
    dichiarati = list(richiesta.allergeni_utente)
    for nome, parole_chiave in PAROLE_ALLERGENI.items():
        if not any(p in testo for p in parole_chiave):
            continue
        if ritiro:
            dichiarati = [a for a in dichiarati if a != nome]
        elif any(p in testo for p in PAROLE_DICHIARAZIONE) and nome not in dichiarati:
            dichiarati.append(nome)
    return dichiarati


def esito_allergene(nome: str) -> EsitoAllergene:
    if nome.startswith("altro:"):
        return EsitoAllergene(allergene=nome, esito="non_verificabile", campo=None, dettaglio="allergene fuori dai 14 previsti")
    esito, campo, dettaglio = ESITI_ESEMPIO.get(nome, ("assente", None, "ingredienti compilati, nessuna corrispondenza"))
    return EsitoAllergene(allergene=nome, esito=esito, campo=campo, dettaglio=dettaglio)


def scheda(allergeni_utente: list[str]) -> SchedaProdotto:
    return SchedaProdotto(
        codice_a_barre=PRODOTTO.codice_a_barre,
        nome=PRODOTTO.nome,
        marca="Marca di esempio",
        nutriscore="b",
        valori_100g=ValoriNutrizionali(energia_kcal=430, grassi=15.0, zuccheri=18.0, sale=0.6, proteine=8.0),
        allergeni=[esito_allergene(a) for a in allergeni_utente] if allergeni_utente else None,
    )


def prepara(richiesta: RichiestaChat) -> dict:
    domanda = richiesta.messaggi[-1].contenuto.lower()
    allergeni_utente = aggiorna_allergeni(richiesta)
    if "errore" in domanda:
        return {"errore": EventoErrore(
            codice="modello_non_raggiungibile",
            messaggio="Risposta simulata: il modello non è raggiungibile.",
            allergeni_utente=allergeni_utente,
            prodotti_recenti=richiesta.prodotti_recenti,
        )}
    if any(p in domanda for p in ("allerg", "guscio", "glutine", "biscott")):
        strumenti = [
            ("cerca_prodotto", {"nome": "biscotti"}, 180),
            ("verifica_allergeni", {"codice_a_barre": PRODOTTO.codice_a_barre, "allergeni": allergeni_utente}, 412),
        ]
        testo = "Risposta **simulata**. Ho controllato i biscotti integrali di esempio."
        scheda_prodotto = scheda(allergeni_utente)
        avvisi = []
        if any(e.esito == "presente" for e in (scheda_prodotto.allergeni or [])):
            avvisi.append("Il prodotto contiene un allergene che hai dichiarato: non è adatto a te.")
        return {
            "testo": testo, "fonti": [], "strumenti": strumenti, "schede": [scheda_prodotto], "avvisi": avvisi,
            "allergeni_utente": allergeni_utente, "prodotti_recenti": [PRODOTTO],
        }
    strumenti = [("cerca_linee_guida", {"query": richiesta.messaggi[-1].contenuto}, 230)]
    testo = (
        "Risposta **simulata** dall'agente finto. Le linee guida consigliano di limitare gli zuccheri semplici "
        f"e preferire alimenti poco trasformati. {CITAZIONE}\n\n- Frutta e verdura ogni giorno\n- Dolci con moderazione"
    )
    return {
        "testo": testo, "fonti": [FONTE], "strumenti": strumenti, "schede": [], "avvisi": [],
        "allergeni_utente": allergeni_utente, "prodotti_recenti": richiesta.prodotti_recenti,
    }


def parole(testo: str) -> list[str]:
    pezzi = testo.split(" ")
    return [p + (" " if i < len(pezzi) - 1 else "") for i, p in enumerate(pezzi)]


def sse(evento) -> str:
    return f"event: {NOMI_EVENTI[type(evento)]}\ndata: {evento.model_dump_json()}\n\n"


@app.post("/chat")
async def chat(richiesta: RichiestaChat):
    async def genera():
        esito = prepara(richiesta)
        await asyncio.sleep(0.2)
        if "errore" in esito:
            yield sse(esito["errore"])
            return
        for numero, (nome, argomenti, durata_ms) in enumerate(esito["strumenti"], 1):
            id_chiamata = f"finto-{numero}"
            yield sse(EventoStrumentoInizio(id=id_chiamata, nome=nome, argomenti=argomenti))
            await asyncio.sleep(0.3)
            yield sse(EventoStrumentoFine(id=id_chiamata, nome=nome, esito="ok", durata_ms=durata_ms))
        testo_completo = esito["testo"] + "".join(f"\n\n> ⚠ {a}" for a in esito["avvisi"])
        for p in parole(testo_completo):
            yield sse(EventoToken(testo=p))
            await asyncio.sleep(PAUSA_TOKEN)
        yield sse(EventoFonti(fonti=esito["fonti"]))
        yield sse(EventoFine(
            testo_completo=testo_completo,
            allergeni_utente=esito["allergeni_utente"],
            prodotti_recenti=esito["prodotti_recenti"],
            schede_prodotto=esito["schede"],
            avvisi=esito["avvisi"],
        ))

    return StreamingResponse(genera(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.get("/salute")
async def salute():
    return {"agente": "ok", "modello": "ok", "mcp": "ok"}
