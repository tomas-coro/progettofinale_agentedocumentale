"""Test della parte RAG. Richiedono l'indice: eseguire prima `python -m retrieval.ingest`."""

import pytest

from retrieval import config
from retrieval.chunking import crea_chunk
from retrieval.ingest import gia_indicizzata
from retrieval.parsing import estrai_paragrafi
from retrieval.search import cerca_linee_guida, elenco_direttive

richiede_indice = pytest.mark.skipif(not gia_indicizzata(), reason="indice non presente: eseguire python -m retrieval.ingest")


@pytest.fixture(scope="module")
def paragrafi():
    return estrai_paragrafi(config.PDF_PATH)


def test_parsing_trova_tutte_le_direttive(paragrafi):
    assert {p.direttiva for p in paragrafi} == set(range(0, 14))


def test_metadati_paragrafi(paragrafi):
    for p in paragrafi:
        assert p.sezione and p.titolo_direttiva
        assert 15 <= p.pagina <= 230


def test_chunk_rispettano_sezioni_e_lunghezza(paragrafi):
    chunks = crea_chunk(paragrafi, config.CHUNK_MAX_CHARS, config.CHUNK_OVERLAP_CHARS)
    sezioni = {(p.direttiva, p.sezione) for p in paragrafi}
    assert len({c.id for c in chunks}) == len(chunks)
    for c in chunks:
        assert (c.direttiva, c.sezione) in sezioni
        assert len(c.testo) <= config.CHUNK_MAX_CHARS + 50
        assert c.pagina <= c.pagina_fine


@richiede_indice
def test_domanda_sui_dolci_trova_direttiva_6():
    r = cerca_linee_guida("Con quale frequenza è opportuno consumare dolci?", k=5)
    assert r["errore"] is None
    assert 6 in [x["direttiva"] for x in r["risultati"][:3]]


@richiede_indice
def test_risultati_hanno_fonte_completa():
    r = cerca_linee_guida("quanta acqua bere al giorno", k=3)
    assert r["risultati"]
    for x in r["risultati"]:
        assert {"testo", "direttiva", "titolo_direttiva", "sezione", "pagina", "punteggio", "fonte"} <= x.keys()
        assert 0 <= x["punteggio"] <= 1
    punteggi = [x["punteggio"] for x in r["risultati"]]
    assert punteggi == sorted(punteggi, reverse=True)


@richiede_indice
def test_filtro_direttiva():
    r = cerca_linee_guida("quanto consumarne al giorno", direttiva=7, k=5)
    assert r["errore"] is None
    assert r["direttiva"]["numero"] == 7
    assert all(x["direttiva"] == 7 for x in r["risultati"])


@richiede_indice
@pytest.mark.parametrize("parola", ["sale", "zuccheri", "legumi", "allergeni", "glutine"])
def test_parola_chiave_breve_trova_risultati(parola):
    r = cerca_linee_guida(parola)
    assert r["errore"] is None, r["errore"]


@richiede_indice
def test_filtro_direttiva_per_titolo():
    r = cerca_linee_guida("consumo consigliato", direttiva="alcoliche")
    assert r["direttiva"]["numero"] == 8


@richiede_indice
def test_direttiva_inesistente():
    r = cerca_linee_guida("zuccheri", direttiva=99)
    assert r["errore"]["codice"] == "DIRETTIVA_INESISTENTE"
    assert r["risultati"] == []
    assert len(r["errore"]["direttive_disponibili"]) == 14


@richiede_indice
@pytest.mark.parametrize("query", [
    "Come si cambia una gomma bucata dell'automobile?",
    "Chi ha vinto il campionato di calcio nel 2006?",
    "Qual è la sintassi di un ciclo for in Python?",
])
def test_domanda_fuori_ambito_nessun_risultato(query):
    r = cerca_linee_guida(query)
    assert r["errore"]["codice"] == "NESSUN_RISULTATO"
    assert r["risultati"] == []


def test_query_vuota():
    r = cerca_linee_guida("   ")
    assert r["errore"]["codice"] == "QUERY_VUOTA"


@richiede_indice
def test_k_limitato():
    r = cerca_linee_guida("frutta e verdura", k=500)
    assert r["k"] == config.K_MAX
    assert len(r["risultati"]) <= config.K_MAX


@richiede_indice
def test_elenco_direttive():
    d = elenco_direttive()
    assert [x["numero"] for x in d] == list(range(0, 14))
