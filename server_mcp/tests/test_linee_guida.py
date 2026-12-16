"""Test della ricerca di prova nelle linee guida."""

from pathlib import Path

from server_mcp.linee_guida import LineeGuidaProva

# Testo troncato a 50 caratteri per poter verificare il troncamento.
L = LineeGuidaProva(Path(__file__).parents[1] / "dati" / "linee_guida_prova.json", max_caratteri=50)


def test_trova_dolci():
    p = L.cerca("frequenza consumo dolci")
    assert p and p[0].direttiva == 6 and p[0].testo.startswith("[PROVA]") and len(p[0].testo) <= 50


def test_filtro_direttiva_e_k():
    assert all(x.direttiva == 6 for x in L.cerca("dolci", direttiva=6))
    assert len(L.cerca("alimentazione", k=2)) <= 2
    assert len(L.cerca("alimentazione", k=50)) <= 8


def test_nessun_risultato():
    assert L.cerca("motore diesel turbo") == []


def test_direttive():
    assert 6 in L.direttive()
