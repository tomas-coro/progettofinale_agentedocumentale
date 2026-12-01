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
