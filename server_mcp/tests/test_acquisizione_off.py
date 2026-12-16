"""Test dello script di acquisizione da Open Food Facts. Nessun test usa la rete:
le risposte dell'API sono dizionari scritti qui, e la funzione che scarica è finta."""

import json

import pytest

from server_mcp.acquisizione_off import (ErroreAcquisizione, converti, main,
                                         scarica_catalogo, scarica_categoria)
from server_mcp.catalogo import Catalogo, crea_db

# Un prodotto come lo restituisce l'API di ricerca di Open Food Facts (accorciato).
PRODOTTO_OFF = {
    "code": "8076809573252",
    "product_name_it": "Pan di Stelle",
    "product_name": "Pan di Stelle biscuits",
    "brands": "Mulino Bianco, Barilla",
    "nutriscore_grade": "e",
    "nutriments": {
        "energy-kcal_100g": 489, "fat_100g": 21, "sugars_100g": 29,
        "salt_100g": 0.6, "proteins_100g": 7.4, "fiber_100g": 3,
    },
    "ingredients_text_it": "farina di frumento, zucchero, nocciole, latte scremato in polvere",
    "allergens_tags": ["en:gluten", "en:milk", "en:nuts"],
    "traces_tags": ["en:peanuts"],
}


def off(**modifiche):
    """Aiuto: copia di PRODOTTO_OFF con alcuni campi cambiati (None = campo tolto)."""
    p = json.loads(json.dumps(PRODOTTO_OFF))
    for chiave, valore in modifiche.items():
        if valore is None:
            p.pop(chiave, None)
        else:
            p[chiave] = valore
    return p


# ---------------------------------------------------------------- converti
def test_converti_prodotto_completo():
    assert converti(PRODOTTO_OFF, "biscotti") == {
        "codice_a_barre": "8076809573252",
        "nome": "Pan di Stelle",
        "marca": "Mulino Bianco",  # solo la prima marca dell'elenco
        "categoria": "biscotti",
        "nutriscore": "e",
        "energia_kcal": 489.0,
        "grassi": 21.0,
        "zuccheri": 29.0,
        "sale": 0.6,
        "proteine": 7.4,
        "ingredienti": "farina di frumento, zucchero, nocciole, latte scremato in polvere",
        "allergens_tags": ["en:gluten", "en:milk", "en:nuts"],
        "traces_tags": ["en:peanuts"],
    }


def test_senza_nome_italiano_usa_il_nome_generico():
    assert converti(off(product_name_it=""), "biscotti")["nome"] == "Pan di Stelle biscuits"


@pytest.mark.parametrize("modifiche", [
    {"code": None},                                   # niente codice a barre
    {"code": "abc123"},                               # codice non numerico
    {"product_name_it": None, "product_name": None},  # niente nome
    {"brands": "  "},                                 # niente marca
])
def test_prodotti_senza_dati_essenziali_scartati(modifiche):
    assert converti(off(**modifiche), "biscotti") is None


def test_valori_mancanti_restano_none_mai_inventati():
    riga = converti(off(nutriments={"energy-kcal_100g": 489}, nutriscore_grade="unknown"), "biscotti")
    assert riga["energia_kcal"] == 489.0
    assert riga["zuccheri"] is None and riga["sale"] is None
    assert riga["nutriscore"] is None


def test_valore_non_numerico_diventa_none():
    assert converti(off(nutriments={"sugars_100g": "n.d."}), "biscotti")["zuccheri"] is None


def test_ingredienti_vuoti_diventano_none():
    # Importante: senza ingredienti la verifica degli allergeni dà «non_verificabile», mai «assente».
    assert converti(off(ingredients_text_it="   "), "biscotti")["ingredienti"] is None
    assert converti(off(ingredients_text_it=None), "biscotti")["ingredienti"] is None


def test_tag_mancanti_diventano_liste_vuote():
    riga = converti(off(allergens_tags=None, traces_tags=None), "biscotti")
    assert riga["allergens_tags"] == [] and riga["traces_tags"] == []


def test_formato_di_search_a_licious():
    # La ricerca nuova dà le marche come lista con prefisso «xx:» e chiama i tag allergens / traces.
    p = off(brands=["xx:Mulino Bianco", "xx:Barilla"], allergens_tags=None, traces_tags=None)
    p["allergens"] = ["en:gluten", "en:milk"]
    p["traces"] = ["en:peanuts"]
    riga = converti(p, "biscotti")
    assert riga["marca"] == "Mulino Bianco"
    assert riga["allergens_tags"] == ["en:gluten", "en:milk"]
    assert riga["traces_tags"] == ["en:peanuts"]


def test_lista_di_marche_vuota_scartata():
    assert converti(off(brands=[]), "biscotti") is None


# ---------------------------------------------------------------- scarica
class ApiFinta:
    """Sostituisce la chiamata HTTP: restituisce le pagine preparate e ricorda le richieste."""

    def __init__(self, pagine):
        self.pagine = pagine
        self.richieste = []

    def __call__(self, url):
        self.richieste.append(url)
        return self.pagine[len(self.richieste) - 1]


def test_scarica_categoria_tiene_solo_i_validi_e_si_ferma_al_numero_chiesto():
    pagina1 = {"hits": [off(code="1"), off(brands=""), off(code="2")]}
    pagina2 = {"hits": [off(code="3"), off(code="4")]}
    api = ApiFinta([pagina1, pagina2])
    righe = scarica_categoria("biscotti", "biscuits", 3, api, pausa_s=0)
    assert [r["codice_a_barre"] for r in righe] == ["1", "2", "3"]
    assert len(api.richieste) == 2
    assert "en%3Abiscuits" in api.richieste[0] and "page=2" in api.richieste[1]


def test_scarica_categoria_si_ferma_quando_finiscono_i_prodotti():
    api = ApiFinta([{"hits": [off(code="1")]}, {"hits": []}])
    assert len(scarica_categoria("biscotti", "biscuits", 10, api, pausa_s=0)) == 1


def test_risposta_senza_prodotti_e_un_errore_chiaro():
    with pytest.raises(ErroreAcquisizione):
        scarica_categoria("biscotti", "biscuits", 5, ApiFinta([{"errore": "x"}]), pausa_s=0)


def test_scarica_catalogo_toglie_i_doppioni_tra_categorie():
    api = ApiFinta([
        {"hits": [off(code="1"), off(code="2")]},  # biscotti
        {"hits": [off(code="2"), off(code="3")]},  # cereali: "2" è già nei biscotti
    ])
    righe = scarica_catalogo({"biscotti": "biscuits", "cereali": "breakfast-cereals"}, 2, api, pausa_s=0)
    assert [(r["codice_a_barre"], r["categoria"]) for r in righe] == [
        ("1", "biscotti"), ("2", "biscotti"), ("3", "cereali")]


# ---------------------------------------------------------------- main
def test_main_scrive_un_json_che_il_catalogo_sa_caricare(tmp_path):
    uscita = tmp_path / "catalogo_off.json"
    api = ApiFinta([{"hits": [off(code="1")]}, {"hits": []}] * 4)
    main(["--per-categoria", "1", "--uscita", str(uscita), "--pausa", "0"], api)

    db = tmp_path / "c.db"
    crea_db(uscita, db)
    trovati = Catalogo(db).cerca_per_nome("pan di stelle")
    assert trovati[0]["codice_a_barre"] == "1"
    assert trovati[0]["allergens_tags"] == ["en:gluten", "en:milk", "en:nuts"]


def test_main_senza_prodotti_non_scrive_il_file(tmp_path):
    uscita = tmp_path / "catalogo_off.json"
    api = ApiFinta([{"hits": []}] * 4)
    with pytest.raises(ErroreAcquisizione):
        main(["--per-categoria", "1", "--uscita", str(uscita), "--pausa", "0"], api)
    assert not uscita.exists()
