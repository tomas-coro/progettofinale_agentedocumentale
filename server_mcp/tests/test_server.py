"""Test del server MCP con i metodi in-process di FastMCP (nessuna rete)."""

import json

from server_mcp.server import crea_server


async def test_elenco_e_chiamata(cat, ricerca):
    srv = crea_server(cat, ricerca)
    nomi = {t.name for t in await srv.list_tools()}
    assert nomi == {"cerca_prodotto", "verifica_allergeni", "cerca_linee_guida"}
    risultato = await srv.call_tool(
        "verifica_allergeni", {"codice_a_barre": "0000000000002", "allergeni": ["noci"]}
    )
    assert "tracce" in json.dumps(risultato, default=str)


class RicercaRotta:
    """Ricerca finta che va sempre in crash, come un indice danneggiato."""

    def direttive(self) -> set[int]:
        return set(range(1, 14))

    def cerca(self, query, direttiva=None, k=4):
        raise RuntimeError("indice danneggiato")


async def test_crash_del_catalogo_diventa_errore_interno(tmp_path, ricerca):
    # Database senza tabelle: la query solleva sqlite3.OperationalError.
    from server_mcp.catalogo import Catalogo

    srv = crea_server(Catalogo(tmp_path / "vuoto.db"), ricerca)
    risultato = await srv.call_tool(
        "verifica_allergeni", {"codice_a_barre": "0000000000002", "allergeni": ["noci"]}
    )
    testo = json.dumps(risultato, default=str)
    assert "errore_interno" in testo


async def test_crash_della_ricerca_diventa_errore_interno(cat):
    srv = crea_server(cat, RicercaRotta())
    risultato = await srv.call_tool("cerca_linee_guida", {"query": "dolci"})
    testo = json.dumps(risultato, default=str)
    assert "errore_interno" in testo
