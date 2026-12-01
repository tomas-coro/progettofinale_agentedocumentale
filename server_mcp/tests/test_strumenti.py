"""Test dei tre strumenti, chiamati direttamente come funzioni Python."""

import pytest

from server_mcp import strumenti as s


@pytest.mark.parametrize("nome", [None, "", "   "])
def test_parametri_non_validi(cat, nome):
    assert s.cerca_prodotto(cat, nome=nome).codice == "parametri_non_validi"


def test_codice_vince_sul_nome(cat):
    r = s.cerca_prodotto(cat, nome="cereali", codice_a_barre="0000000000001")
    assert r.esito == "ok" and [p.codice_a_barre for p in r.prodotti] == ["0000000000001"]


def test_nessun_prodotto_e_troppi(cat):
    assert s.cerca_prodotto(cat, nome="caviale").codice == "nessun_prodotto"
    r = s.cerca_prodotto(cat, nome="cereali")
    assert r.codice == "corrispondenze_eccessive" and len(r.suggerimenti) == 5


def test_verifica_allergeni(cat):
    r = s.verifica_allergeni(cat, "0000000000001", ["arachidi"])
    assert r.esito == "ok" and r.esiti[0].esito == "presente"
    assert s.verifica_allergeni(cat, "123", ["latte"]).codice == "prodotto_inesistente"
    r = s.verifica_allergeni(cat, "0000000000003", ["latte"])
    assert r.codice == "dati_allergeni_mancanti" and r.esiti[0].esito == "non_verificabile"


def test_linee_guida(ricerca):
    assert s.cerca_linee_guida(ricerca, "dolci frequenza").esito == "ok"
    assert s.cerca_linee_guida(ricerca, "motore diesel").codice == "nessun_risultato_pertinente"
    assert s.cerca_linee_guida(ricerca, "dolci", direttiva=99).codice == "direttiva_inesistente"
