"""Test dell'esecutore degli strumenti MCP, con strumenti finti (nessun server)."""

import pytest
from langchain_core.tools import StructuredTool, ToolException

from agente.client_mcp import crea_esecutore
from agente.nodi.strumenti import ErroreArgomenti


def strumento(nome, funzione) -> StructuredTool:
    return StructuredTool.from_function(coroutine=funzione, name=nome, description="finto")


async def test_decodifica_il_json_dei_blocchi_di_testo():
    async def cerca(nome: str):
        # Così l'adattatore MCP restituisce il contenuto: una lista di blocchi di testo.
        return [{"type": "text", "text": '{"esito": "ok", "prodotti": []}'}]

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    assert await esegui("cerca_prodotto", {"nome": "x"}) == {"esito": "ok", "prodotti": []}


async def test_strumento_inesistente():
    esegui = crea_esecutore([])
    with pytest.raises(ErroreArgomenti):
        await esegui("inventato", {})


async def test_errore_dello_strumento_diventa_errore_argomenti():
    async def cerca(nome: str):
        raise ToolException("Input validation error: nome is required")

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    with pytest.raises(ErroreArgomenti, match="nome"):
        await esegui("cerca_prodotto", {"nome": "x"})


async def test_argomenti_che_non_rispettano_lo_schema():
    async def cerca(nome: str):
        return '{"esito": "ok", "prodotti": []}'

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    with pytest.raises(ErroreArgomenti):
        await esegui("cerca_prodotto", {"marca": "x"})  # manca «nome»


async def test_guasto_tecnico_non_viene_nascosto():
    async def cerca(nome: str):
        raise ConnectionError("server giù")

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    with pytest.raises(ConnectionError):
        await esegui("cerca_prodotto", {"nome": "x"})
