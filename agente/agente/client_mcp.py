"""Collegamento al server MCP: elenco degli strumenti e funzione per eseguirli.

L'adattatore `langchain-mcp-adapters` trasforma ogni strumento MCP in uno
strumento LangChain (`BaseTool`). Gli strumenti servono a due cose:
1. il modello ne riceve la descrizione (bind_tools) e decide quando usarli;
2. l'`Esecutore` li chiama davvero quando il grafo lo chiede.
"""

import asyncio
import json

from langchain_core.tools import BaseTool, ToolException
from langchain_mcp_adapters.client import MultiServerMCPClient
from pydantic import ValidationError

from agente.nodi.strumenti import ErroreArgomenti, Esecutore


class ErroreServer(Exception):
    """Il server MCP ha risposto `errore_interno` anche all'ultimo tentativo."""


def _testo_del_risultato(contenuto) -> str:
    """L'adattatore restituisce una stringa oppure una lista di blocchi {"type": "text", "text": ...}."""
    if isinstance(contenuto, str):
        return contenuto
    return "".join(b.get("text", "") for b in contenuto if isinstance(b, dict) and b.get("type") == "text")


def crea_esecutore(strumenti: list[BaseTool], tentativi_extra: int = 2, pausa_s: float = 1.0) -> Esecutore:
    """Crea la funzione (nome, argomenti) → risultato JSON decodificato.

    Tre tipi di problema, trattati in modo diverso:
    - argomenti sbagliati → ErroreArgomenti subito, il modello può correggersi;
    - errori di dominio (es. nessun_prodotto) → risultato normale per il modello;
    - guasti tecnici (server giù, `errore_interno`) → nuovi tentativi qui,
      fino a `tentativi_extra` con `pausa_s` secondi di attesa; poi l'eccezione
      sale e il nodo `strumenti` chiude il turno con strumento_non_disponibile.
    """
    per_nome = {s.name: s for s in strumenti}

    async def chiama_una_volta(strumento: BaseTool, argomenti: dict) -> dict:
        """Una sola chiamata allo strumento, senza nuovi tentativi."""
        try:
            contenuto = await strumento.ainvoke(argomenti)
        except (ToolException, ValidationError) as e:
            # Argomenti rifiutati dallo schema o dal server: il modello può correggersi.
            raise ErroreArgomenti(str(e)) from e
        risultato = json.loads(_testo_del_risultato(contenuto))
        if risultato.get("codice") == "errore_interno":
            # Il server è andato in crash: è un guasto tecnico, non un errore del modello.
            raise ErroreServer(risultato.get("messaggio", "errore interno del server"))
        return risultato

    async def esegui(nome: str, argomenti: dict) -> dict:
        strumento = per_nome.get(nome)
        if strumento is None:
            raise ErroreArgomenti(f"Lo strumento «{nome}» non esiste. Strumenti disponibili: {sorted(per_nome)}.")

        for tentativo in range(tentativi_extra + 1):
            try:
                return await chiama_una_volta(strumento, argomenti)
            except ErroreArgomenti:
                raise  # riprovare con gli stessi argomenti non servirebbe
            except Exception:
                # Guasto tecnico: all'ultimo tentativo lo lasciamo salire,
                # altrimenti aspettiamo un po' e riproviamo.
                if tentativo == tentativi_extra:
                    raise
                await asyncio.sleep(pausa_s)

    return esegui


async def carica_esecutore(
    url: str, tentativi_extra: int = 2, pausa_s: float = 1.0
) -> tuple[list[BaseTool], Esecutore]:
    """Si collega al server MCP, scarica gli strumenti e prepara l'esecutore."""
    client = MultiServerMCPClient(
        {"spesa": {"url": url, "transport": "streamable_http"}},
        # Senza questa opzione un errore dello strumento tornerebbe come testo normale;
        # così diventa una ToolException, che trasformiamo in ErroreArgomenti.
        handle_tool_errors=False,
    )
    strumenti = await client.get_tools()
    return strumenti, crea_esecutore(strumenti, tentativi_extra, pausa_s)
