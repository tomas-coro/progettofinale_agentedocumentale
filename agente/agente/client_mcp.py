"""Collegamento al server MCP: elenco degli strumenti e funzione per eseguirli.

L'adattatore `langchain-mcp-adapters` trasforma ogni strumento MCP in uno
strumento LangChain (`BaseTool`). Gli strumenti servono a due cose:
1. il modello ne riceve la descrizione (bind_tools) e decide quando usarli;
2. l'`Esecutore` li chiama davvero quando il grafo lo chiede.
"""

import json

from langchain_core.tools import BaseTool, ToolException
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import ValidationError

from agente.nodi.strumenti import ErroreArgomenti, Esecutore


def _testo_del_risultato(contenuto) -> str:
    """L'adattatore restituisce una stringa oppure una lista di blocchi {"type": "text", "text": ...}."""
    if isinstance(contenuto, str):
        return contenuto
    return "".join(b.get("text", "") for b in contenuto if isinstance(b, dict) and b.get("type") == "text")


def crea_esecutore(strumenti: list[BaseTool]) -> Esecutore:
    """Crea la funzione (nome, argomenti) → risultato JSON decodificato."""
    per_nome = {s.name: s for s in strumenti}

    async def esegui(nome: str, argomenti: dict) -> dict:
        strumento = per_nome.get(nome)
        if strumento is None:
            raise ErroreArgomenti(f"Lo strumento «{nome}» non esiste. Strumenti disponibili: {sorted(per_nome)}.")
        try:
            contenuto = await strumento.ainvoke(argomenti)
        except (ToolException, ValidationError) as e:
            # Argomenti rifiutati dallo schema o dal server: il modello può correggersi.
            raise ErroreArgomenti(str(e)) from e
        # Ogni altra eccezione (server giù, timeout...) è un guasto tecnico: la lasciamo salire.
        return json.loads(_testo_del_risultato(contenuto))

    return esegui


async def carica_esecutore(url: str) -> tuple[list[BaseTool], Esecutore]:
    """Si collega al server MCP, scarica gli strumenti e prepara l'esecutore."""
    client = MultiServerMCPClient(
        {"spesa": {"url": url, "transport": "streamable_http"}},
        # Senza questa opzione un errore dello strumento tornerebbe come testo normale;
        # così diventa una ToolException, che trasformiamo in ErroreArgomenti.
        handle_tool_errors=False,
    )
    strumenti = await client.get_tools()
    return strumenti, crea_esecutore(strumenti)
