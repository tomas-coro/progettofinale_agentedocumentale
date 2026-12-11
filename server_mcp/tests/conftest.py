"""Fixture condivise dai test del server MCP."""

from pathlib import Path

import pytest

from server_mcp.catalogo import Catalogo, crea_db
from server_mcp.linee_guida import LineeGuidaProva

DATI = Path(__file__).parents[1] / "dati"


@pytest.fixture
def cat(tmp_path):
    """Catalogo di prova nuovo, in una cartella temporanea."""
    crea_db(DATI / "catalogo_prova.json", tmp_path / "c.db")
    return Catalogo(tmp_path / "c.db")


@pytest.fixture
def ricerca():
    """Ricerca di prova nelle linee guida."""
    return LineeGuidaProva(DATI / "linee_guida_prova.json")
