"""Test dell'adattatore per il server MCP (stessi casi dei test di LineeGuidaProva)."""

import pytest

from retrieval.ingest import gia_indicizzata

pytestmark = pytest.mark.skipif(not gia_indicizzata(), reason="indice non presente: eseguire python -m retrieval.ingest")

CAMPI_PASSAGGIO = {"testo", "direttiva", "titolo_direttiva", "sezione", "pagina", "punteggio"}


@pytest.fixture(scope="module")
def L():
    from retrieval.linee_guida import LineeGuidaCREA

    return LineeGuidaCREA(max_caratteri=50)


def test_trova_dolci(L):
    p = L.cerca("Con quale frequenza è opportuno consumare dolci?")
    assert p and 6 in [x["direttiva"] for x in p]
    assert all(len(x["testo"]) <= 50 for x in p)


def test_campi_del_contratto(L):
    for x in L.cerca("quanta acqua bere"):
        assert set(x) == CAMPI_PASSAGGIO


def test_filtro_direttiva_e_k(L):
    assert all(x["direttiva"] == 6 for x in L.cerca("dolci", direttiva=6))
    assert len(L.cerca("alimentazione", k=2)) <= 2
    assert len(L.cerca("alimentazione", k=50)) <= 8


def test_nessun_risultato(L):
    assert L.cerca("motore diesel turbo") == []


def test_direttive(L):
    assert L.direttive() == set(range(0, 14))
