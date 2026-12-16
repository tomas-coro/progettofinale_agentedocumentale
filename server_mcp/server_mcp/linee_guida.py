"""Ricerca di PROVA nelle Linee guida per una sana alimentazione (CREA, 2018).

È un segnaposto: legge pochi passaggi scritti a mano (che iniziano con
«[PROVA]») e li ordina con un punteggio di sovrapposizione di parole.
Quando il collega del retrieval avrà pronta la ricerca vera, basterà
sostituire questa classe con una che abbia lo stesso metodo `cerca`.
"""

import json
import re
from pathlib import Path

from condivisi.contratti import Passaggio

# Sotto questa frazione di parole trovate il passaggio non è pertinente.
SOGLIA_PUNTEGGIO = 0.2

# Numero massimo di passaggi restituiti, qualunque sia il k richiesto.
K_MASSIMO = 8


def _parole(testo: str) -> set[str]:
    """Insieme delle parole (in minuscolo) del testo con almeno 3 lettere."""
    return {p for p in re.findall(r"\w+", testo.lower()) if len(p) >= 3}


def _tronca(testo: str, max_caratteri: int) -> str:
    """Taglia il testo a `max_caratteri`, segnalando il taglio con «…»."""
    if len(testo) <= max_caratteri:
        return testo
    return testo[: max_caratteri - 1].rstrip() + "…"


class LineeGuidaProva:
    """Ricerca per parole chiave su un file JSON di passaggi di prova."""

    def __init__(self, percorso_json: Path, max_caratteri: int = 800):
        self.passaggi: list[dict] = json.loads(percorso_json.read_text(encoding="utf-8"))
        self.max_caratteri = max_caratteri

    def direttive(self) -> set[int]:
        """Numeri delle direttive presenti nei dati (serve per l'errore `direttiva_inesistente`)."""
        return {p["direttiva"] for p in self.passaggi}

    def cerca(self, query: str, direttiva: int | None = None, k: int = 4) -> list[Passaggio]:
        """Restituisce al massimo `k` passaggi pertinenti, dal più al meno pertinente."""
        parole_query = _parole(query)
        if not parole_query:
            return []  # query senza parole utili: nessun risultato

        trovati: list[Passaggio] = []
        for p in self.passaggi:
            if direttiva is not None and p["direttiva"] != direttiva:
                continue
            # Punteggio = frazione delle parole della query presenti nel passaggio.
            parole_passaggio = _parole(f"{p['testo']} {p['sezione']} {p['titolo_direttiva']}")
            punteggio = len(parole_query & parole_passaggio) / len(parole_query)
            if punteggio < SOGLIA_PUNTEGGIO:
                continue
            trovati.append(
                Passaggio(
                    testo=_tronca(p["testo"], self.max_caratteri),
                    direttiva=p["direttiva"],
                    titolo_direttiva=p["titolo_direttiva"],
                    sezione=p["sezione"],
                    pagina=p["pagina"],
                    punteggio=round(punteggio, 3),
                )
            )

        trovati.sort(key=lambda x: x.punteggio, reverse=True)
        k = max(0, min(k, K_MASSIMO))  # k tra 0 e 8
        return trovati[:k]
