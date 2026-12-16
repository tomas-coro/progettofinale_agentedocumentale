"""Nodo `finalizza`: prepara i dati per l'interfaccia alla fine del turno.

Non usa il modello: è solo codice, quindi è deterministico e testabile.
Lavora sui messaggi del turno corrente (quelli dopo l'ultima domanda dell'utente):
1. fonti: i passaggi delle linee guida citati nella risposta;
2. schede prodotto: i prodotti trovati, con l'esito degli allergeni;
3. rete di sicurezza: se l'utente ha allergeni, ogni scheda deve avere
   l'esito della verifica; se manca, lo chiede direttamente al server MCP;
4. avvisi: emessi come token in coda alla risposta, così il testo salvato è completo.

Il testo della risposta è già stato mostrato (streaming): qui si possono
solo AGGIUNGERE avvisi, non correggere la risposta.
"""

import json
import re

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langgraph.config import get_stream_writer

from agente.istruzioni import (
    AVVISO_CITAZIONE,
    AVVISO_ERRORE_ALLERGENI,
    AVVISO_ETICHETTA,
    AVVISO_VERIFICA_AUTOMATICA,
)
from agente.nodi.strumenti import Esecutore
from agente.stato import StatoAgente, aggiorna_prodotti_recenti
from condivisi.contratti import EventoToken, Fonte, SchedaProdotto

# Formato delle citazioni chiesto al modello: [Direttiva N, p. X]
CITAZIONE = re.compile(r"\[Direttiva (\d+), p\. (\d+)\]")

# Strumenti che usano i dati di Open Food Facts (fanno scattare l'avviso etichetta).
STRUMENTI_PRODOTTI = {"cerca_prodotto", "verifica_allergeni"}


def estrai_citazioni(testo: str) -> set[tuple[int, int]]:
    """Restituisce le citazioni del testo come coppie (direttiva, pagina)."""
    return {(int(direttiva), int(pagina)) for direttiva, pagina in CITAZIONE.findall(testo)}


def messaggi_del_turno(messaggi: list[AnyMessage]) -> list[AnyMessage]:
    """I messaggi dopo l'ultima domanda dell'utente (il turno corrente)."""
    for i in range(len(messaggi) - 1, -1, -1):
        if isinstance(messaggi[i], HumanMessage):
            return messaggi[i + 1 :]
    return list(messaggi)


def _risultati_ok(turno: list[AnyMessage], nome_strumento: str) -> list[dict]:
    """I risultati con esito «ok» dello strumento indicato, già decodificati."""
    risultati = []
    for m in turno:
        if isinstance(m, ToolMessage) and m.name == nome_strumento:
            try:
                dati = json.loads(m.content)
            except (TypeError, json.JSONDecodeError):
                continue  # risultato illeggibile: lo ignoriamo
            if dati.get("esito") == "ok":
                risultati.append(dati)
    return risultati


def _testo_risposta(turno: list[AnyMessage]) -> str:
    """Il testo dell'ultima risposta del modello nel turno."""
    for m in reversed(turno):
        if isinstance(m, AIMessage):
            return m.text
    return ""


def _fonti(passaggi: list[dict], testo: str) -> tuple[list[dict], bool]:
    """Fonti da mostrare e se c'è una citazione che non corrisponde a nessun passaggio."""
    citazioni = estrai_citazioni(testo)
    recuperate = {(p["direttiva"], p["pagina"]) for p in passaggi}
    citazione_inventata = bool(citazioni - recuperate)

    # Se il modello ha citato, mostriamo solo i passaggi citati; altrimenti tutti.
    if citazioni:
        passaggi = [p for p in passaggi if (p["direttiva"], p["pagina"]) in citazioni]

    fonti: list[dict] = []
    for p in passaggi:
        fonte = Fonte(
            direttiva=p["direttiva"],
            titolo_direttiva=p["titolo_direttiva"],
            sezione=p["sezione"],
            pagina=p["pagina"],
        ).model_dump()
        if fonte not in fonti:  # due passaggi della stessa sezione e pagina → una fonte
            fonti.append(fonte)
    return fonti, citazione_inventata


def _non_verificabili(allergeni: list[str]) -> list[dict]:
    """Esiti da mostrare quando la verifica non è riuscita."""
    return [
        {"allergene": a, "esito": "non_verificabile", "campo": None, "dettaglio": "verifica non riuscita"}
        for a in allergeni
    ]


def _chiave(allergene: str) -> str:
    """Forma confrontabile di un nome: «altro:Kiwi » e «kiwi» diventano entrambi «kiwi».

    Serve perché nel prompt il modello vede gli allergeni senza il prefisso «altro:»
    e li passa così a verifica_allergeni.
    """
    return allergene.strip().lower().removeprefix("altro:").strip()


def _manca_verifica(esiti: list[dict] | None, allergeni_utente: list[str]) -> bool:
    """Vero se la scheda non ha l'esito di tutti gli allergeni dell'utente."""
    if esiti is None:
        return True
    verificati = {_chiave(e["allergene"]) for e in esiti}
    return any(_chiave(a) not in verificati for a in allergeni_utente)


def crea_nodo_finalizza(esegui: Esecutore, prodotti_recenti_max: int):
    """Crea il nodo; `esegui` chiama gli strumenti MCP senza passare dal modello."""

    async def verifica(codice: str, allergeni: list[str]) -> list[dict]:
        """Chiama verifica_allergeni; in caso di problemi tutto è «non_verificabile»."""
        try:
            risultato = await esegui("verifica_allergeni", {"codice_a_barre": codice, "allergeni": allergeni})
        except Exception:
            return _non_verificabili(allergeni)
        # Anche un errore come «dati_allergeni_mancanti» porta gli esiti: li usiamo.
        return risultato.get("esiti") or _non_verificabili(allergeni)

    async def scheda_da_codice(codice: str) -> dict | None:
        """Chiama cerca_prodotto per codice a barre; None se non riesce."""
        try:
            risultato = await esegui("cerca_prodotto", {"codice_a_barre": codice})
        except Exception:
            return None
        if risultato.get("esito") != "ok" or not risultato.get("prodotti"):
            return None
        return SchedaProdotto.model_validate(risultato["prodotti"][0]).model_dump()

    async def finalizza(stato: StatoAgente) -> dict:
        writer = get_stream_writer()
        turno = messaggi_del_turno(stato["messaggi"])
        testo = _testo_risposta(turno)
        allergeni_utente = stato.get("allergeni_utente", [])
        prodotti_recenti = stato.get("prodotti_recenti", [])
        avvisi: list[str] = []

        # 1. Fonti dalle ricerche nelle linee guida.
        passaggi = [p for r in _risultati_ok(turno, "cerca_linee_guida") for p in r["passaggi"]]
        fonti, citazione_inventata = _fonti(passaggi, testo)
        if citazione_inventata:
            avvisi.append(AVVISO_CITAZIONE)

        # 2. Una scheda per codice a barre, con gli esiti già verificati nel turno.
        schede: dict[str, dict] = {}
        for r in _risultati_ok(turno, "cerca_prodotto"):
            for p in r["prodotti"]:
                schede.setdefault(p["codice_a_barre"], SchedaProdotto.model_validate(p).model_dump())
        esiti_turno = {
            r["prodotto"]["codice_a_barre"]: r["esiti"] for r in _risultati_ok(turno, "verifica_allergeni")
        }
        for codice, scheda in schede.items():
            if codice in esiti_turno:
                scheda["allergeni"] = esiti_turno[codice]

        # 3. Rete di sicurezza: serve solo se l'utente ha dichiarato allergeni.
        verifica_automatica = False
        if allergeni_utente:
            # 3a. Schede del turno senza l'esito di tutti gli allergeni.
            for codice, scheda in schede.items():
                if _manca_verifica(scheda["allergeni"], allergeni_utente):
                    scheda["allergeni"] = await verifica(codice, allergeni_utente)
                    avvisi.append(AVVISO_VERIFICA_AUTOMATICA.format(nome=scheda["nome"]))
                    verifica_automatica = True

            # 3b. Prodotti di turni precedenti nominati nella risposta.
            for recente in prodotti_recenti:
                codice = recente["codice_a_barre"]
                if codice in schede or recente["nome"].lower() not in testo.lower():
                    continue
                scheda = await scheda_da_codice(codice)
                verifica_automatica = True
                if scheda is None:
                    # Non possiamo mostrare nulla su questo prodotto: lo diciamo.
                    if AVVISO_ERRORE_ALLERGENI not in avvisi:
                        avvisi.append(AVVISO_ERRORE_ALLERGENI)
                    continue
                esiti = esiti_turno.get(codice)
                if _manca_verifica(esiti, allergeni_utente):
                    esiti = await verifica(codice, allergeni_utente)
                    avvisi.append(AVVISO_VERIFICA_AUTOMATICA.format(nome=scheda["nome"]))
                scheda["allergeni"] = esiti
                schede[codice] = scheda

        # 4. Avviso etichetta se sono stati usati dati di Open Food Facts.
        strumenti_prodotti_usati = any(
            isinstance(m, ToolMessage) and m.name in STRUMENTI_PRODOTTI for m in turno
        )
        if strumenti_prodotti_usati or verifica_automatica:
            avvisi.append(AVVISO_ETICHETTA)

        # Gli avvisi vanno in coda al testo come citazione Markdown.
        for avviso in avvisi:
            writer({"evento": "token", "dati": EventoToken(testo="\n\n> ⚠ " + avviso).model_dump()})

        # 5. I prodotti delle schede diventano i più recenti.
        schede_finali = [SchedaProdotto.model_validate(s).model_dump() for s in schede.values()]
        nuovi = [{"codice_a_barre": s["codice_a_barre"], "nome": s["nome"]} for s in schede_finali]

        return {
            "fonti": fonti,
            "schede_prodotto": schede_finali,
            "avvisi": avvisi,
            "prodotti_recenti": aggiorna_prodotti_recenti(prodotti_recenti, nuovi, prodotti_recenti_max),
        }

    return finalizza
