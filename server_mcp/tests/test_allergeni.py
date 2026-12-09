"""Test del dizionario e della verifica deterministica degli allergeni."""

import pytest

from server_mcp.allergeni import risolvi_allergene, verifica

# Prodotto di esempio: contiene glutine e arachidi, può contenere tracce di frutta a guscio.
PROD = {
    "ingredienti": "farina, zucchero",
    "allergens_tags": ["en:gluten", "en:peanuts"],
    "traces_tags": ["en:nuts"],
}


@pytest.mark.parametrize(
    "testo,atteso",
    [
        ("arachidi", "arachidi"),
        ("  Arachidi ", "arachidi"),
        ("nocciola", "frutta_a_guscio"),
        ("Uovo", "uova"),
        ("lattosio", "latte"),
        ("frutta_a_guscio", "frutta_a_guscio"),
        ("kiwi", None),
        ("altro:kiwi", None),
        # Un allergene dei 14 salvato per errore come «altro:» viene comunque riconosciuto.
        ("altro:uovo", "uova"),
        ("altro: Nocciole", "frutta_a_guscio"),
    ],
)
def test_risolvi_allergene(testo, atteso):
    assert risolvi_allergene(testo) == atteso


def esito(prodotto, allergene):
    """Aiuto: verifica un solo allergene e restituisce il suo esito."""
    return verifica(prodotto, [allergene])[0]


def test_presente():
    e = esito(PROD, "arachidi")
    assert (e.esito, e.campo) == ("presente", "allergens_tags")


def test_tracce():
    e = esito(PROD, "noci")
    assert (e.esito, e.campo) == ("tracce", "traces_tags")


def test_assente_solo_con_ingredienti():
    assert esito(PROD, "latte").esito == "assente"


@pytest.mark.parametrize("ingredienti", [None, "", "   "])
def test_senza_ingredienti_non_verificabile(ingredienti):
    p = {**PROD, "ingredienti": ingredienti, "allergens_tags": [], "traces_tags": []}
    assert esito(p, "latte").esito == "non_verificabile"


def test_presente_vince_anche_senza_ingredienti():
    p = {**PROD, "ingredienti": None}
    assert esito(p, "arachidi").esito == "presente"


@pytest.mark.parametrize("a", ["kiwi", "altro:kiwi"])
def test_allergene_sconosciuto(a):
    e = esito(PROD, a)
    assert e.esito == "non_verificabile" and e.campo is None and e.allergene == a
