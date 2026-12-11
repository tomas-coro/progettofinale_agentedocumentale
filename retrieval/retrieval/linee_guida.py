"""Ricerca vera nelle Linee guida CREA 2018 per il server MCP.

Stessa interfaccia di `server_mcp.linee_guida.LineeGuidaProva`, quindi nel server basta
sostituire `LineeGuidaProva(percorso_json, max_caratteri)` con `LineeGuidaCREA(max_caratteri)`.
I passaggi sono dizionari con i campi di `condivisi.contratti.Passaggio`
(`RisultatoPassaggi` li valida e li converte).
"""

from retrieval import search
from retrieval.store import collezione, embed_query

# Numero massimo di passaggi restituiti, qualunque sia il k richiesto (come LineeGuidaProva).
K_MASSIMO = 8


def _tronca(testo: str, max_caratteri: int | None) -> str:
    if max_caratteri is None or len(testo) <= max_caratteri:
        return testo
    return testo[: max_caratteri - 1].rstrip() + "…"


class LineeGuidaCREA:
    """Ricerca semantica sull'indice Chroma creato da `python -m retrieval.ingest`."""

    def __init__(self, max_caratteri: int | None = None):
        self.max_caratteri = max_caratteri
        # Carica subito modello e indice: la prima domanda non deve aspettare ~10 s.
        collezione()
        embed_query("riscaldamento")

    def direttive(self) -> set[int]:
        """Numeri delle direttive presenti nell'indice (0 = Introduzione, 1-13)."""
        return {d["numero"] for d in search.elenco_direttive()}

    def cerca(self, query: str, direttiva: int | None = None, k: int = 4) -> list[dict]:
        """Restituisce al massimo `k` passaggi pertinenti, dal più al meno pertinente."""
        k = max(0, min(k, K_MASSIMO))
        if k == 0:
            return []
        risposta = search.cerca_linee_guida(query, direttiva, k)
        errore = risposta["errore"]
        if errore and errore["codice"] == "INDICE_NON_DISPONIBILE":
            # Guasto tecnico: il server MCP lo trasforma in `errore_interno`.
            raise RuntimeError(errore["messaggio"])
        return [
            {
                "testo": _tronca(r["testo"], self.max_caratteri),
                "direttiva": r["direttiva"],
                "titolo_direttiva": r["titolo_direttiva"],
                "sezione": r["sezione"],
                "pagina": r["pagina"],
                "punteggio": r["punteggio"],
            }
            for r in risposta["risultati"]
        ]
