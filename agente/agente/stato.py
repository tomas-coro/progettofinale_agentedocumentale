"""Stato del grafo LangGraph e funzioni che lo aggiornano.

Lo stato è il "quaderno" condiviso dai nodi: ogni nodo legge quello che gli
serve e restituisce solo i campi che vuole cambiare.
"""

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


def unisci_allergeni(vecchi: list[str], nuovi: list[str]) -> list[str]:
    """Unione senza duplicati, mantenendo l'ordine: un allergene non si perde mai.

    LangGraph la usa come "reducer": quando un nodo restituisce
    `allergeni_utente`, il valore viene unito a quello esistente invece di sostituirlo.
    """
    return vecchi + [a for a in nuovi if a not in vecchi]


def aggiorna_prodotti_recenti(vecchi: list[dict], nuovi: list[dict], massimo: int) -> list[dict]:
    """Aggiunge in fondo i prodotti nuovi e tiene solo gli ultimi `massimo`.

    Un prodotto già presente viene spostato in fondo: il più recente è sempre l'ultimo.
    """
    codici_nuovi = {p["codice_a_barre"] for p in nuovi}
    risultato = [p for p in vecchi if p["codice_a_barre"] not in codici_nuovi]
    for p in nuovi:
        # Evita duplicati anche all'interno della lista dei nuovi.
        risultato = [r for r in risultato if r["codice_a_barre"] != p["codice_a_barre"]]
        risultato.append(p)
    return risultato[-massimo:] if massimo > 0 else []


class StatoAgente(TypedDict):
    """Campi dello stato (specifica 5.1)."""

    # Conversazione: add_messages aggiunge i nuovi messaggi a quelli esistenti.
    messaggi: Annotated[list[AnyMessage], add_messages]
    # Allergeni dell'utente (nomi canonici o «altro:...»): si accumulano, non si perdono.
    allergeni_utente: Annotated[list[str], unisci_allergeni]
    # Ultimi prodotti visti [{codice_a_barre, nome}], il più recente in fondo.
    prodotti_recenti: list[dict]
    # Classificazione della domanda fatta dal router.
    ambito: Literal["in_ambito", "fuori_ambito", "medico"]
    # Chiamate al modello fatte in questo turno (riparte da 0 a ogni richiesta).
    iterazioni: int
    # Dati per l'interfaccia, raccolti durante il turno.
    fonti: list[dict]
    schede_prodotto: list[dict]
    avvisi: list[str]
    # Codice di errore, se qualcosa è andato storto.
    errore: str | None
