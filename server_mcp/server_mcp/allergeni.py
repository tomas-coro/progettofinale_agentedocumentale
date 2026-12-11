"""Dizionario dei 14 allergeni UE e verifica deterministica su un prodotto.

La verifica NON usa il modello linguistico: confronta i tag di Open Food Facts
del prodotto con il tag dell'allergene richiesto. Così il risultato è sempre
lo stesso e si può testare senza database.
"""

from condivisi.contratti import ALLERGENI_CANONICI, EsitoAllergene

# Nome canonico -> tag Open Food Facts e sinonimi italiani (singolare e plurale).
# Il nome canonico stesso viene riconosciuto anche senza stare tra i sinonimi.
ALLERGENI: dict[str, dict] = {
    "glutine": {
        "tag": "en:gluten",
        "sinonimi": ["glutine", "frumento", "grano", "orzo", "segale", "avena", "farro", "kamut"],
    },
    "crostacei": {
        "tag": "en:crustaceans",
        "sinonimi": ["crostaceo", "crostacei", "gambero", "gamberi", "gamberetti", "aragosta", "granchio"],
    },
    "uova": {"tag": "en:eggs", "sinonimi": ["uova", "uovo"]},
    "pesce": {"tag": "en:fish", "sinonimi": ["pesce", "pesci"]},
    "arachidi": {
        "tag": "en:peanuts",
        "sinonimi": ["arachide", "arachidi", "nocciolina", "noccioline"],
    },
    "soia": {"tag": "en:soybeans", "sinonimi": ["soia"]},
    # «lattosio» è un'intolleranza, ma per prudenza lo trattiamo come latte.
    "latte": {"tag": "en:milk", "sinonimi": ["latte", "lattosio", "latticini", "latticino"]},
    "frutta_a_guscio": {
        "tag": "en:nuts",
        "sinonimi": [
            "frutta a guscio", "noce", "noci", "nocciola", "nocciole", "mandorla", "mandorle",
            "pistacchio", "pistacchi", "anacardo", "anacardi",
        ],
    },
    "sedano": {"tag": "en:celery", "sinonimi": ["sedano"]},
    "senape": {"tag": "en:mustard", "sinonimi": ["senape"]},
    "sesamo": {"tag": "en:sesame-seeds", "sinonimi": ["sesamo", "semi di sesamo"]},
    "solfiti": {
        "tag": "en:sulphur-dioxide-and-sulphites",
        "sinonimi": ["solfito", "solfiti", "anidride solforosa"],
    },
    "lupini": {"tag": "en:lupin", "sinonimi": ["lupino", "lupini"]},
    "molluschi": {
        "tag": "en:molluscs",
        "sinonimi": ["mollusco", "molluschi", "cozze", "vongole", "calamari", "polpo"],
    },
}

# Controllo di coerenza: il dizionario deve avere esattamente i 14 canonici del contratto.
assert tuple(ALLERGENI) == ALLERGENI_CANONICI

# Testi mostrati all'utente quando non possiamo dare una risposta sicura.
DETTAGLIO_SCONOSCIUTO = "allergene non gestito: controlla l'elenco ingredienti in etichetta"
DETTAGLIO_SENZA_INGREDIENTI = "ingredienti non disponibili per questo prodotto"


def _normalizza(testo: str) -> str:
    """Minuscolo, trattini bassi trasformati in spazi, spazi superflui tolti."""
    return " ".join(testo.lower().replace("_", " ").split())


# Indice inverso costruito una volta sola: testo normalizzato -> nome canonico.
_INDICE: dict[str, str] = {}
for _canonico, _voce in ALLERGENI.items():
    _INDICE[_normalizza(_canonico)] = _canonico
    for _sinonimo in _voce["sinonimi"]:
        _INDICE[_normalizza(_sinonimo)] = _canonico


def risolvi_allergene(testo: str) -> str | None:
    """Restituisce il nome canonico dell'allergene, oppure None se non è tra i 14.

    Il prefisso «altro:» viene tolto prima di cercare: il router può salvare
    per errore un sinonimo dei 14 come «altro:uovo», che deve valere «uova».
    Un vero allergene fuori dai 14 (es. «altro:kiwi») resta None.
    """
    pulito = testo.strip().lower().removeprefix("altro:")
    return _INDICE.get(_normalizza(pulito))


def _ha_ingredienti(prodotto: dict) -> bool:
    """Vero se il prodotto ha un elenco ingredienti non vuoto."""
    ingredienti = prodotto.get("ingredienti")
    return bool(ingredienti and ingredienti.strip())


def _verifica_uno(prodotto: dict, allergene: str) -> EsitoAllergene:
    """Applica le regole della specifica (6.3) a un singolo allergene, in ordine."""
    canonico = risolvi_allergene(allergene)

    # 1. Allergene non riconosciuto: non possiamo dire nulla.
    if canonico is None:
        return EsitoAllergene(
            allergene=allergene, esito="non_verificabile", campo=None,
            dettaglio=DETTAGLIO_SCONOSCIUTO,
        )

    tag = ALLERGENI[canonico]["tag"]

    # 2. Dichiarato tra gli allergeni del prodotto.
    if tag in prodotto.get("allergens_tags", []):
        return EsitoAllergene(
            allergene=allergene, esito="presente", campo="allergens_tags",
            dettaglio=f"{tag} presente negli allergeni dichiarati",
        )

    # 3. Dichiarato come possibile traccia.
    if tag in prodotto.get("traces_tags", []):
        return EsitoAllergene(
            allergene=allergene, esito="tracce", campo="traces_tags",
            dettaglio=f"{tag} presente nelle possibili tracce",
        )

    # 4. Senza ingredienti non possiamo affermare che sia assente.
    if not _ha_ingredienti(prodotto):
        return EsitoAllergene(
            allergene=allergene, esito="non_verificabile", campo=None,
            dettaglio=DETTAGLIO_SENZA_INGREDIENTI,
        )

    # 5. Ingredienti noti e nessun tag corrispondente: assente.
    return EsitoAllergene(
        allergene=allergene, esito="assente", campo=None,
        dettaglio=f"{tag} non presente né negli allergeni né nelle tracce",
    )


def verifica(prodotto: dict, allergeni: list[str]) -> list[EsitoAllergene]:
    """Verifica ogni allergene richiesto sul prodotto e restituisce un esito per ciascuno.

    `prodotto` deve avere le chiavi `ingredienti`, `allergens_tags`, `traces_tags`.
    Il campo `allergene` di ogni esito è la stringa ricevuta, senza modifiche.
    """
    return [_verifica_uno(prodotto, a) for a in allergeni]
