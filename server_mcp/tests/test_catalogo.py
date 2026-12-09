"""Test del catalogo prodotti di prova su SQLite."""

from pathlib import Path

from server_mcp.catalogo import Catalogo, a_prodotto, crea_db

# Il file JSON con i prodotti di prova, nella cartella `dati` del pacchetto.
JSON = Path(__file__).parents[1] / "dati" / "catalogo_prova.json"


def catalogo(tmp_path):
    """Aiuto: crea un database nuovo in una cartella temporanea e lo apre."""
    db = tmp_path / "c.db"
    crea_db(JSON, db)
    return Catalogo(db)


def test_almeno_dodici_prodotti_e_per_codice(tmp_path):
    c = catalogo(tmp_path)
    assert "en:peanuts" in c.per_codice("0000000000001")["allergens_tags"]
    assert c.per_codice("9999") is None


def test_cerca_per_nome_case_insensitive_e_marca(tmp_path):
    c = catalogo(tmp_path)
    assert {r["codice_a_barre"] for r in c.cerca_per_nome("frollini")} == {"0000000000001", "0000000000002"}
    assert len(c.cerca_per_nome("forno alfa")) >= 2
    assert len(c.cerca_per_nome("cereali")) >= 6
    assert c.cerca_per_nome("frollini", categoria="yogurt") == []


def test_valore_mancante_resta_none(tmp_path):
    assert a_prodotto(catalogo(tmp_path).per_codice("0000000000004")).valori_100g.zuccheri is None


def test_crea_db_non_sovrascrive(tmp_path):
    db = tmp_path / "c.db"
    crea_db(JSON, db)
    m = db.stat().st_mtime_ns
    crea_db(JSON, db)
    assert db.stat().st_mtime_ns == m
