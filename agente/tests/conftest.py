"""Dati e finti esecutori condivisi dai test del nodo `finalizza`.

I prodotti hanno i valori del catalogo di prova (server_mcp/dati/catalogo_prova.json).
"""

import pytest


@pytest.fixture
def prodotto_1() -> dict:
    """«Frollini Dorati» come lo restituisce cerca_prodotto."""
    return {
        "codice_a_barre": "0000000000001",
        "nome": "Frollini Dorati",
        "marca": "Forno Alfa",
        "categoria": "biscotti",
        "nutriscore": "d",
        "valori_100g": {"energia_kcal": 495, "grassi": 22.0, "zuccheri": 24.0, "sale": 0.55, "proteine": 8.0},
    }


@pytest.fixture
def passaggi_13_e_4() -> list[dict]:
    """Due passaggi come li restituisce cerca_linee_guida.

    La pagina 120 della direttiva 13 serve solo come formato di citazione
    nei test: non deve coincidere con i dati di prova.
    """
    return [
        {
            "testo": "[PROVA] Testo della direttiva 13.",
            "direttiva": 13,
            "titolo_direttiva": "Sostenibilità delle diete: tutti possiamo fare qualcosa",
            "sezione": "Diete sostenibili",
            "pagina": 120,
            "punteggio": 0.9,
        },
        {
            "testo": "[PROVA] L'acqua è la bevanda da preferire durante la giornata.",
            "direttiva": 4,
            "titolo_direttiva": "Bevi ogni giorno acqua in abbondanza",
            "sezione": "Idratazione",
            "pagina": 58,
            "punteggio": 0.5,
        },
    ]


@pytest.fixture
def esegui_mai():
    """Esecutore che non deve mai essere chiamato: se succede, il test fallisce."""

    async def esegui(nome: str, argomenti: dict) -> dict:
        raise AssertionError(f"strumento chiamato senza motivo: {nome}")

    return esegui


@pytest.fixture
def esegui_finto_prodotto_1(prodotto_1):
    """Esecutore che risponde come il server MCP per «Frollini Dorati»."""

    async def esegui(nome: str, argomenti: dict) -> dict:
        if nome == "cerca_prodotto":
            return {"esito": "ok", "prodotti": [prodotto_1]}
        if nome == "verifica_allergeni":
            return {
                "esito": "ok",
                "prodotto": {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"},
                "marca": "Forno Alfa",
                "esiti": [
                    {"allergene": a, "esito": "presente", "campo": "allergens_tags", "dettaglio": ""}
                    for a in argomenti["allergeni"]
                ],
            }
        raise AssertionError(f"strumento inatteso: {nome}")

    return esegui
