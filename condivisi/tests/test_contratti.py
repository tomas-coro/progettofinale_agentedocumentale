import pytest
from pydantic import ValidationError

from condivisi.contratti import (
    ALLERGENI_CANONICI,
    NOMI_EVENTI,
    EsitoAllergene,
    EventoErrore,
    EventoToken,
    RichiestaChat,
)


def test_richiesta_valida():
    r = RichiestaChat(messaggi=[{"ruolo": "utente", "contenuto": "ciao"}])
    assert r.allergeni_utente == [] and r.prodotti_recenti == []


@pytest.mark.parametrize(
    "messaggi",
    [
        [],
        [{"ruolo": "assistente", "contenuto": "x"}],
        [{"ruolo": "utente", "contenuto": ""}],
        [{"ruolo": "utente", "contenuto": "   "}],  # solo spazi
        [{"ruolo": "utente", "contenuto": "\n\t "}],  # solo a capo e tabulazioni
    ],
)
def test_richiesta_non_valida(messaggi):
    with pytest.raises(ValidationError):
        RichiestaChat(messaggi=messaggi)


def test_esito_allergene_rifiuta_valori_sconosciuti():
    with pytest.raises(ValidationError):
        EsitoAllergene(allergene="latte", esito="forse", campo=None, dettaglio="")


def test_evento_errore_porta_campi_persistenti():
    e = EventoErrore(
        codice="limite_iterazioni", messaggio="m", allergeni_utente=["latte"], prodotti_recenti=[]
    )
    assert e.allergeni_utente == ["latte"]
    assert NOMI_EVENTI[EventoErrore] == "errore"
    assert NOMI_EVENTI[EventoToken] == "token"


def test_evento_errore_rifiuta_codici_sconosciuti():
    with pytest.raises(ValidationError):
        EventoErrore(codice="boh", messaggio="m", allergeni_utente=[], prodotti_recenti=[])


def test_quattordici_allergeni_canonici():
    assert len(ALLERGENI_CANONICI) == 14 and "frutta_a_guscio" in ALLERGENI_CANONICI
