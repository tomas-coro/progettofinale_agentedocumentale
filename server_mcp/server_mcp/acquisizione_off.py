"""Scarica prodotti veri da Open Food Facts e li salva nel formato del catalogo.

Uso (dalla radice del repository, serve internet):
    python -m server_mcp.acquisizione_off --per-categoria 50 --uscita dati/catalogo_off.json

Il file prodotto ha lo stesso formato di `server_mcp/dati/catalogo_prova.json`,
quindi `crea_db` lo carica senza modifiche: basta indicarlo al server con la
variabile CATALOGO_JSON. I dati scaricati NON vanno messi su Git.

Regole di conversione (mai dati inventati):
- prodotti senza codice a barre numerico, nome o marca vengono scartati;
- valori nutrizionali e Nutri-Score mancanti o non validi restano None;
- ingredienti mancanti restano None: così la verifica allergeni risponde
  «non_verificabile» e non «assente».
"""

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

# Indirizzo della ricerca di Open Food Facts («search-a-licious»). La vecchia
# API /api/v2/search il 16/12/2026 rispondeva 503 a quasi tutte le ricerche.
# Open Food Facts chiede un User-Agent che identifichi l'applicazione e di
# non fare troppe richieste di seguito: per questo c'è una pausa tra le pagine.
URL_RICERCA = "https://search.openfoodfacts.org/search"
USER_AGENT = "AgenteSpesaProgettoScolastico/0.1"
PRODOTTI_PER_PAGINA = 50

# Nostre categorie → categoria di Open Food Facts (tassonomia in inglese).
CATEGORIE = {
    "biscotti": "biscuits",
    "cereali": "breakfast-cereals",
    "yogurt": "yogurts",
    "bevande": "non-alcoholic-beverages",
}

# Campi chiesti all'API: solo quelli che usiamo, così le risposte sono piccole.
# search-a-licious chiama i tag degli allergeni `allergens` e `traces`.
CAMPI = [
    "code", "product_name_it", "product_name", "brands", "nutriscore_grade",
    "nutriments", "ingredients_text_it", "allergens", "traces",
]

# Nostra colonna → nome del valore per 100 g in `nutriments` di Open Food Facts.
NUTRIENTI = {
    "energia_kcal": "energy-kcal_100g",
    "grassi": "fat_100g",
    "zuccheri": "sugars_100g",
    "sale": "salt_100g",
    "proteine": "proteins_100g",
}


class ErroreAcquisizione(Exception):
    """Errore chiaro: rete assente, risposta non valida, nessun prodotto."""


def _testo(valore) -> str | None:
    """Stringa senza spazi ai lati, oppure None se manca o è vuota."""
    if not isinstance(valore, str) or not valore.strip():
        return None
    return valore.strip()


def _numero(valore) -> float | None:
    """Numero decimale, oppure None se manca o non è un numero."""
    if isinstance(valore, bool):
        return None
    try:
        return float(valore)
    except (TypeError, ValueError):
        return None


def _prima_marca(brands) -> str | None:
    """Prima marca dell'elenco.

    La vecchia API dà una stringa separata da virgole («Mulino Bianco, Barilla»),
    search-a-licious una lista con un prefisso di lingua («xx:Mulino Bianco»).
    """
    if isinstance(brands, list):
        marca = _testo(brands[0]) if brands else None
    else:
        marca = _testo((_testo(brands) or "").split(",")[0])
    if marca is not None and marca.startswith("xx:"):
        marca = _testo(marca[3:])
    return marca


def _tag(prodotto: dict, chiave_vecchia: str, chiave_nuova: str) -> list[str]:
    """Lista di tag (es. «en:peanuts») da uno dei due nomi del campo, vuota se manca."""
    valore = prodotto.get(chiave_vecchia)
    if valore is None:
        valore = prodotto.get(chiave_nuova)
    return [v for v in (valore or []) if isinstance(v, str)]


def converti(prodotto: dict, categoria: str) -> dict | None:
    """Trasforma un prodotto di Open Food Facts in una riga del catalogo.

    Restituisce None se mancano i dati essenziali (codice, nome, marca).
    """
    codice = _testo(prodotto.get("code"))
    nome = _testo(prodotto.get("product_name_it")) or _testo(prodotto.get("product_name"))
    marca = _prima_marca(prodotto.get("brands"))
    if codice is None or not codice.isdigit() or nome is None or marca is None:
        return None

    nutriscore = _testo(prodotto.get("nutriscore_grade"))
    if nutriscore is not None:
        nutriscore = nutriscore.lower()
    if nutriscore not in ("a", "b", "c", "d", "e"):  # es. "unknown", "not-applicable"
        nutriscore = None

    nutrimenti = prodotto.get("nutriments") or {}
    riga = {
        "codice_a_barre": codice,
        "nome": nome,
        "marca": marca,
        "categoria": categoria,
        "nutriscore": nutriscore,
    }
    for colonna, chiave_off in NUTRIENTI.items():
        riga[colonna] = _numero(nutrimenti.get(chiave_off))
    riga["ingredienti"] = _testo(prodotto.get("ingredients_text_it"))
    riga["allergens_tags"] = _tag(prodotto, "allergens_tags", "allergens")
    riga["traces_tags"] = _tag(prodotto, "traces_tags", "traces")
    return riga


def chiedi_api(url: str) -> dict:
    """Chiamata HTTP vera all'API (nei test viene sostituita da una finta)."""
    richiesta = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(richiesta, timeout=60) as risposta:
            return json.loads(risposta.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ErroreAcquisizione(f"Open Food Facts ha risposto con codice {e.code} ({url})") from e
    except urllib.error.URLError as e:
        raise ErroreAcquisizione(f"Open Food Facts non raggiungibile: {e.reason}") from e
    except json.JSONDecodeError as e:
        raise ErroreAcquisizione("Risposta di Open Food Facts non leggibile (forse troppe richieste)") from e


def _url_pagina(categoria_off: str, pagina: int) -> str:
    """Indirizzo di una pagina di ricerca: prodotti venduti in Italia, i più scansionati prima."""
    parametri = {
        "q": f'categories:"en:{categoria_off}" AND countries:"en:italy"',
        "fields": ",".join(CAMPI),
        "sort_by": "-unique_scans_n",
        "page_size": PRODOTTI_PER_PAGINA,
        "page": pagina,
    }
    return f"{URL_RICERCA}?{urllib.parse.urlencode(parametri)}"


def scarica_categoria(categoria: str, categoria_off: str, quanti: int,
                      chiedi: Callable[[str], dict], pausa_s: float) -> list[dict]:
    """Scarica pagina dopo pagina finché non ha `quanti` prodotti validi o finiscono i risultati."""
    righe: list[dict] = []
    pagina = 1
    while len(righe) < quanti:
        if pagina > 1:
            time.sleep(pausa_s)  # rispetta il limite di richieste di Open Food Facts
        risposta = chiedi(_url_pagina(categoria_off, pagina))
        prodotti = risposta.get("hits")  # search-a-licious mette i prodotti in `hits`
        if not isinstance(prodotti, list):
            raise ErroreAcquisizione(f"Risposta senza elenco di prodotti per la categoria {categoria}")
        if not prodotti:
            break  # risultati finiti
        for prodotto in prodotti:
            riga = converti(prodotto, categoria)
            if riga is not None and len(righe) < quanti:
                righe.append(riga)
        pagina += 1
    return righe


def scarica_catalogo(categorie: dict[str, str], per_categoria: int,
                     chiedi: Callable[[str], dict], pausa_s: float) -> list[dict]:
    """Scarica tutte le categorie. Un prodotto già visto in una categoria precedente non si ripete."""
    catalogo: list[dict] = []
    visti: set[str] = set()
    for i, (categoria, categoria_off) in enumerate(categorie.items()):
        if i > 0:
            time.sleep(pausa_s)
        righe = scarica_categoria(categoria, categoria_off, per_categoria, chiedi, pausa_s)
        nuove = [r for r in righe if r["codice_a_barre"] not in visti]
        visti.update(r["codice_a_barre"] for r in nuove)
        catalogo.extend(nuove)
        print(f"{categoria}: {len(nuove)} prodotti", flush=True)
    return catalogo


def main(argomenti: list[str] | None = None, chiedi: Callable[[str], dict] = chiedi_api) -> None:
    lettore = argparse.ArgumentParser(description="Scarica il catalogo da Open Food Facts")
    lettore.add_argument("--per-categoria", type=int, default=50, help="prodotti per categoria")
    lettore.add_argument("--uscita", type=Path, default=Path("dati/catalogo_off.json"))
    lettore.add_argument("--pausa", type=float, default=7.0, help="secondi tra due richieste")
    a = lettore.parse_args(argomenti)

    catalogo = scarica_catalogo(CATEGORIE, a.per_categoria, chiedi, a.pausa)
    if not catalogo:
        raise ErroreAcquisizione("Nessun prodotto scaricato: il file non è stato scritto")

    a.uscita.parent.mkdir(parents=True, exist_ok=True)
    a.uscita.write_text(json.dumps(catalogo, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Salvati {len(catalogo)} prodotti in {a.uscita}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except ErroreAcquisizione as e:
        raise SystemExit(f"Errore: {e}")
