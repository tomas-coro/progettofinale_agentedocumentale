"""Strumento cerca_linee_guida: ricerca semantica nelle Linee guida CREA 2018."""

import re
import unicodedata
from functools import lru_cache

from retrieval import config
from retrieval.store import collezione, embed_query

PAROLE_VUOTE = {
    "che", "con", "per", "del", "della", "dello", "dei", "degli", "delle", "nel", "nella", "nei", "negli",
    "alla", "allo", "alle", "agli", "dal", "dalla", "dai", "sul", "sulla", "sui", "una", "uno", "gli",
    "tra", "fra", "non", "piu", "meno", "anche", "come", "cosa", "quale", "quali", "quanto", "quanta",
    "quanti", "quante", "sono", "puo", "posso", "devo", "deve", "essere", "fare", "ogni", "questo",
    "questa", "questi", "linee", "guida", "dicono", "consigliano",
}


def _errore(codice: str, messaggio: str, **extra) -> dict:
    return {"codice": codice, "messaggio": messaggio, **extra}


def _senza_accenti(testo: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", testo.lower()) if not unicodedata.combining(c))


@lru_cache(maxsize=1)
def _direttive_cache() -> tuple[tuple[int, str], ...]:
    metadati = collezione().get(include=["metadatas"])["metadatas"]
    return tuple(sorted({(m["direttiva"], m["titolo_direttiva"]) for m in metadati}))


def _radici(testo: str) -> set[str]:
    # Prefisso di 5 lettere come radice grezza: "zuccheri" e "zuccherate" coincidono.
    parole = re.findall(r"\w+", _senza_accenti(testo))
    return {p[:5] for p in parole if len(p) >= 3 and p not in PAROLE_VUOTE and not p.isdigit()}


def _copertura_lessicale(query: str, testo: str) -> float:
    radici_query = _radici(query)
    if not radici_query:
        return 0.0
    return len(radici_query & _radici(testo)) / len(radici_query)


def _pertinente(query: str, testo: str, punteggio: float) -> bool:
    if punteggio >= config.SOGLIA_PERTINENZA:
        return True
    return punteggio >= config.SOGLIA_MINIMA and _copertura_lessicale(query, testo) > 0.5


def elenco_direttive() -> list[dict]:
    """Direttive presenti nell'indice, utilizzabili come filtro."""
    return [{"numero": n, "titolo": t} for n, t in _direttive_cache()]


def _risolvi_direttiva(direttiva: int | str) -> tuple[int, str] | None:
    direttive = dict(_direttive_cache())
    testo = str(direttiva).strip()
    if testo.isdigit():
        n = int(testo)
        return (n, direttive[n]) if n in direttive else None
    cercato = _senza_accenti(testo)
    trovate = [(n, t) for n, t in direttive.items() if cercato in _senza_accenti(t)]
    return trovate[0] if len(trovate) == 1 else None


def cerca_linee_guida(query: str, direttiva: int | str | None = None, k: int = config.K_DEFAULT) -> dict:
    """Cerca nelle Linee guida CREA 2018 i passaggi più pertinenti alla query.

    Restituisce sempre un dizionario con le chiavi: query, direttiva, k, risultati, errore.
    "errore" è None se la ricerca ha prodotto risultati pertinenti.
    """
    risposta = {"query": query, "direttiva": None, "k": k, "risultati": [], "errore": None}

    if not query or not query.strip():
        risposta["errore"] = _errore("QUERY_VUOTA", "La query di ricerca è vuota.")
        return risposta
    try:
        k = max(1, min(int(k), config.K_MAX))
    except (TypeError, ValueError):
        k = config.K_DEFAULT
    risposta["k"] = k

    try:
        col = collezione()
        if col.count() == 0:
            raise RuntimeError("collezione vuota")
    except Exception as e:
        risposta["errore"] = _errore(
            "INDICE_NON_DISPONIBILE",
            f"Il database delle linee guida non è disponibile o non è stato indicizzato ({e}).",
        )
        return risposta

    filtro = None
    if direttiva not in (None, ""):
        trovata = _risolvi_direttiva(direttiva)
        if trovata is None:
            risposta["errore"] = _errore(
                "DIRETTIVA_INESISTENTE",
                f"La direttiva '{direttiva}' non esiste o è ambigua. Usare il numero di una delle direttive disponibili.",
                direttive_disponibili=elenco_direttive(),
            )
            return risposta
        risposta["direttiva"] = {"numero": trovata[0], "titolo": trovata[1]}
        filtro = {"direttiva": trovata[0]}

    esito = col.query(
        query_embeddings=[embed_query(query.strip())],
        n_results=k,
        where=filtro,
        include=["documents", "metadatas", "distances"],
    )
    for id_, testo, meta, distanza in zip(
        esito["ids"][0], esito["documents"][0], esito["metadatas"][0], esito["distances"][0]
    ):
        punteggio = round(1 - distanza, 3)
        if not _pertinente(query, testo, punteggio):
            continue
        risposta["risultati"].append({
            "id": id_,
            "testo": testo,
            "direttiva": meta["direttiva"],
            "titolo_direttiva": meta["titolo_direttiva"],
            "sezione": meta["sezione"],
            "pagina": meta["pagina"],
            "pagina_fine": meta["pagina_fine"],
            "punteggio": punteggio,
            "fonte": meta["fonte"],
        })

    if not risposta["risultati"]:
        risposta["errore"] = _errore(
            "NESSUN_RISULTATO",
            "Nessun passaggio delle Linee guida CREA 2018 è sufficientemente pertinente alla richiesta.",
        )
    return risposta


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser(description="Prova da riga di comando di cerca_linee_guida")
    p.add_argument("query")
    p.add_argument("--direttiva")
    p.add_argument("-k", type=int, default=config.K_DEFAULT)
    a = p.parse_args()
    print(json.dumps(cerca_linee_guida(a.query, a.direttiva, a.k), ensure_ascii=False, indent=2))
