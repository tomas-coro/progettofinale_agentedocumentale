"""Suddivisione dei paragrafi in chunk che non attraversano mai il confine di una sezione."""

import re
from dataclasses import dataclass
from itertools import groupby

from retrieval.parsing import Paragrafo

FINE_FRASE_RE = re.compile(r"(?<=[.!?;:])\s+(?=[A-ZÀ-Ý“\"(•])|\s+(?=• )")
MIN_CHARS = 40


@dataclass
class Chunk:
    id: str
    testo: str
    direttiva: int
    titolo_direttiva: str
    sezione: str
    pagina: int
    pagina_fine: int

    def testo_per_embedding(self) -> str:
        # L'intestazione dà contesto al vettore anche quando il chunk non nomina l'argomento.
        return f"Direttiva {self.direttiva}: {self.titolo_direttiva}. Sezione: {self.sezione}.\n{self.testo}"


def _frasi(paragrafi: list[Paragrafo], max_chars: int) -> list[tuple[str, int]]:
    frasi: list[tuple[str, int]] = []
    for p in paragrafi:
        for frase in FINE_FRASE_RE.split(p.testo):
            frase = frase.strip()
            while len(frase) > max_chars:  # tabelle linearizzate senza punteggiatura
                taglio = frase.rfind(" ", 0, max_chars)
                taglio = taglio if taglio > 0 else max_chars
                frasi.append((frase[:taglio], p.pagina))
                frase = frase[taglio:].strip()
            if frase:
                frasi.append((frase, p.pagina))
    return frasi


def _unisci(a: str, b: str) -> str:
    # Parola andata a capo con il trattino tra due blocchi/pagine.
    if a.endswith("-") and len(a) > 1 and a[-2].isalpha() and b[:1].islower():
        return a[:-1] + b
    return f"{a} {b}" if a else b


def crea_chunk(paragrafi: list[Paragrafo], max_chars: int, overlap_chars: int) -> list[Chunk]:
    chunk: list[Chunk] = []
    chiave = lambda p: (p.direttiva, p.titolo_direttiva, p.sezione)  # noqa: E731
    for (direttiva, titolo, sezione), gruppo in groupby(paragrafi, key=chiave):
        frasi = _frasi(list(gruppo), max_chars)
        inizio = 0
        while inizio < len(frasi):
            fine, lunghezza = inizio, 0
            while fine < len(frasi) and (fine == inizio or lunghezza + len(frasi[fine][0]) + 1 <= max_chars):
                lunghezza += len(frasi[fine][0]) + 1
                fine += 1
            testo = ""
            for frase, _ in frasi[inizio:fine]:
                testo = _unisci(testo, frase)
            if len(testo) >= MIN_CHARS:
                chunk.append(Chunk(
                    id=f"crea2018-{len(chunk):04d}",
                    testo=testo,
                    direttiva=direttiva,
                    titolo_direttiva=titolo,
                    sezione=sezione,
                    pagina=frasi[inizio][1],
                    pagina_fine=frasi[fine - 1][1],
                ))
            if fine >= len(frasi):
                break
            # Sovrapposizione: il chunk successivo riparte dalle ultime frasi di questo.
            nuovo_inizio, sovrapposti = fine, 0
            while nuovo_inizio - 1 > inizio and sovrapposti + len(frasi[nuovo_inizio - 1][0]) <= overlap_chars:
                nuovo_inizio -= 1
                sovrapposti += len(frasi[nuovo_inizio][0])
            inizio = nuovo_inizio
    return chunk
