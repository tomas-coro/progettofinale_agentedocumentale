"""Estrazione dal PDF CREA di paragrafi con metadati: direttiva, sezione, pagina.

Il PDF non ha segnalibri: la struttura si ricava dal font.
- titolo di direttiva: Calibri-Bold ~13.9 pt, "N. TITOLO"
- titolo di sezione: Calibri-Bold 11 pt (numerato, MAIUSCOLO o breve titolo seguito da testo)
- corpo: Calibri 11 pt
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

# Pagine PDF (base 1) da indicizzare: da "Introduzione" alla fine. Sono escluse
# copertina, crediti, Presentazione e Preface (in inglese).
PRIMA_PAGINA_PDF = 16

SIZE_DIRETTIVA = 13.0
SIZE_TITOLO = 10.5
SIZE_MIN = 8.0
TOLLERANZA_RIGA = 3.0

DIRETTIVA_RE = re.compile(r"^(\d{1,2})\s*\.\s*(.+)$")
NUMERATO_RE = re.compile(r"^(\d{1,2})\s*\.\s*(.*)$")
DIDASCALIA_RE = re.compile(r"^(tabella|figura|fonte|grafico|esempio|nota)\b", re.IGNORECASE)
COME_COMPORTARSI = "COME COMPORTARSI"

# Il font Calibri incorporato codifica male alcune cifre e la punteggiatura dei titoli.
CARATTERI_ERRATI = str.maketrans({
    **{chr(0x03EC + i): str(i) for i in range(10)},  # ϭ ϰ ... -> cifre
    chr(0x0358): ".",  # punto dei titoli numerati
    chr(0x0372): "-",
    chr(0x00AD): "",  # trattino morbido
    chr(0xFB01): "fi",
    chr(0xFB02): "fl",
    chr(0x00A0): " ",  # spazio non separabile
})


@dataclass
class Paragrafo:
    direttiva: int
    titolo_direttiva: str
    sezione: str
    pagina: int
    testo: str


@dataclass
class _Elemento:
    titolo: bool
    testo: str
    size: float
    pagina: int


def _pulisci(testo: str) -> str:
    return re.sub(r"\s+", " ", testo.translate(CARATTERI_ERRATI)).strip()


def _unisci_righe(righe: list[str]) -> str:
    out = ""
    for r in (_pulisci(r) for r in righe):
        if not r:
            continue
        if out.endswith("-") and len(out) > 1 and out[-2].isalpha() and r[:1].islower():
            out = out[:-1] + r
        else:
            out = f"{out} {r}" if out else r
    return out


def _maiuscolo(testo: str) -> bool:
    lettere = [c for c in testo if c.isalpha()]
    return len(lettere) >= 5 and sum(c.isupper() for c in lettere) / len(lettere) > 0.9


def _numerico(testo: str) -> bool:
    compatto = testo.replace(" ", "")
    return not compatto or sum(not c.isalpha() for c in compatto) / len(compatto) > 0.5


def _sentence_case(testo: str) -> str:
    testo = testo.strip().rstrip(".:")
    return testo[:1].upper() + testo[1:].lower()


def _righe_visive(blocco: dict) -> list[tuple[str, float, bool]]:
    """Raggruppa le righe PyMuPDF con la stessa ordinata (il testo giustificato è spezzato parola per parola)."""
    gruppi: list[list[dict]] = []
    for line in blocco.get("lines", []):
        spans = [s for s in line["spans"] if s["text"].strip() and s["size"] >= SIZE_MIN]
        if not spans:
            continue
        for s in spans:
            if "Wingdings" in s["font"] or "Symbol" in s["font"]:
                s["text"] = "• "  # simboli dei punti elenco
        y = (line["bbox"][1] + line["bbox"][3]) / 2
        if gruppi and abs(gruppi[-1][0]["_y"] - y) < TOLLERANZA_RIGA:
            gruppi[-1].extend(spans)
        else:
            spans[0]["_y"] = y
            gruppi.append(spans)
    righe = []
    for spans in gruppi:
        testo = ""
        for prec, s in zip([None] + spans[:-1], spans):
            staccato = prec is None or (
                prec["text"].endswith(" ") or s["text"].startswith(" ")
                or s["bbox"][0] - prec["bbox"][2] > 0.15 * s["size"]
                or s["bbox"][0] < prec["bbox"][0]
            )
            testo += (" " if staccato and testo else "") + s["text"].strip()
        chars_bold = sum(len(s["text"].strip()) for s in spans if "Bold" in s["font"] or s["flags"] & 16)
        chars = sum(len(s["text"].strip()) for s in spans)
        righe.append((testo, max(s["size"] for s in spans), chars_bold / chars > 0.6))
    return righe


def _continua_titolo(precedente: str, riga: str) -> bool:
    if riga.upper().strip() == COME_COMPORTARSI or precedente.upper().strip() == COME_COMPORTARSI:
        return False
    if NUMERATO_RE.match(precedente) and not NUMERATO_RE.match(precedente).group(2).strip():
        return True  # "1." da solo, il titolo è sulla riga successiva
    if riga[:1].islower():
        return True
    return _maiuscolo(precedente) and _maiuscolo(riga)


def _elementi(doc: pymupdf.Document) -> list[_Elemento]:
    elementi: list[_Elemento] = []
    for indice in range(PRIMA_PAGINA_PDF - 1, len(doc)):
        # Il numero stampato sulla pagina è il numero PDF (base 1) meno 1, cioè l'indice base 0.
        pagina = indice
        for blocco in doc[indice].get_text("dict", sort=True)["blocks"]:
            corpo: list[str] = []
            titoli: list[tuple[str, float]] = []
            for testo, size, grassetto in _righe_visive(blocco):
                testo = _pulisci(testo)
                if not testo or (testo.isdigit() and size < 10):
                    continue  # vuota o numero di pagina
                if grassetto and size >= SIZE_TITOLO:
                    if corpo:
                        elementi.append(_Elemento(False, _unisci_righe(corpo), 0, pagina))
                        corpo = []
                    if titoli and _continua_titolo(titoli[-1][0], testo):
                        titoli[-1] = (f"{titoli[-1][0]} {testo}", max(titoli[-1][1], size))
                    else:
                        titoli.append((testo, size))
                else:
                    elementi.extend(_Elemento(True, t, s, pagina) for t, s in titoli)
                    titoli = []
                    corpo.append(testo)
            elementi.extend(_Elemento(True, t, s, pagina) for t, s in titoli)
            if corpo:
                elementi.append(_Elemento(False, _unisci_righe(corpo), 0, pagina))
    return elementi


def _nome_sezione(el: _Elemento, successivo: _Elemento | None) -> str | None:
    testo = el.testo
    if DIDASCALIA_RE.match(testo) or len(testo) > 150:
        return None
    if testo.upper() == COME_COMPORTARSI:
        return "Come comportarsi"
    m = NUMERATO_RE.match(testo)
    if m and m.group(2):
        titolo = m.group(2)
        return _sentence_case(titolo) if _maiuscolo(titolo) else titolo.rstrip(".: ")
    if _maiuscolo(testo):
        return _sentence_case(testo)
    # Titolo breve non numerato: è una sezione solo se è seguito da un paragrafo
    # vero (esclude le intestazioni in grassetto delle tabelle).
    breve = len(testo) <= 100 and testo[:1].isupper() and not testo.endswith(".")
    seguito_da_testo = successivo is not None and (
        (not successivo.titolo and len(successivo.testo) >= 120)
        or successivo.testo.upper() == COME_COMPORTARSI
    )
    return testo.rstrip(".: ") if breve and seguito_da_testo else None


def estrai_paragrafi(pdf_path: Path) -> list[Paragrafo]:
    elementi = _elementi(pymupdf.open(pdf_path))
    paragrafi: list[Paragrafo] = []
    direttiva, titolo_direttiva, sezione = 0, "Introduzione", "Introduzione"
    pila: list[str] = []  # titoli consecutivi senza testo in mezzo

    for i, el in enumerate(elementi):
        if el.titolo:
            m = DIRETTIVA_RE.match(el.testo)
            if el.size >= SIZE_DIRETTIVA and m:
                direttiva, titolo_direttiva = int(m.group(1)), _sentence_case(m.group(2))
                sezione, pila = "Introduzione alla direttiva", []
                continue
            nome = _nome_sezione(el, elementi[i + 1] if i + 1 < len(elementi) else None)
            if nome:
                pila.append(nome)
                sezione = " – ".join(pila)
                continue
        pila = []
        if len(el.testo) >= 3 and not _numerico(el.testo):
            paragrafi.append(Paragrafo(direttiva, titolo_direttiva, sezione, el.pagina, el.testo))
    return paragrafi
