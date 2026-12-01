"""Test delle funzioni che aggiornano lo stato del grafo."""

from agente.stato import aggiorna_prodotti_recenti, unisci_allergeni


def test_unisci_allergeni():
    assert unisci_allergeni(["arachidi"], ["latte", "arachidi"]) == ["arachidi", "latte"]
    assert unisci_allergeni(["arachidi"], []) == ["arachidi"]


def test_prodotti_recenti():
    a, b, c = ({"codice_a_barre": x, "nome": x} for x in "abc")
    # Un prodotto già presente si sposta in fondo (è il più recente).
    assert aggiorna_prodotti_recenti([a, b], [a], 5) == [b, a]
    # Si tengono solo gli ultimi `massimo`.
    assert aggiorna_prodotti_recenti([a, b], [c], 2) == [b, c]
