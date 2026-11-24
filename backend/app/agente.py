import json
from collections.abc import AsyncIterator

import httpx

TIMEOUT_STREAM = httpx.Timeout(connect=5.0, read=300.0, write=10.0, pool=5.0)


def errore_evento(codice: str, messaggio: str) -> tuple[str, dict]:
    return "errore", {"codice": codice, "messaggio": messaggio}


async def leggi_eventi(risposta: httpx.Response) -> AsyncIterator[tuple[str, dict]]:
    evento, dati = "message", []
    async for riga in risposta.aiter_lines():
        if riga == "":
            if dati:
                yield evento, json.loads("\n".join(dati))
            evento, dati = "message", []
        elif riga.startswith("event:"):
            evento = riga[6:].strip()
        elif riga.startswith("data:"):
            dati.append(riga[5:].strip())
    if dati:
        yield evento, json.loads("\n".join(dati))


async def chiedi_stream(agente_url: str, richiesta: dict) -> AsyncIterator[tuple[str, dict]]:
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_STREAM) as client:
            async with client.stream("POST", f"{agente_url}/chat/stream", json=richiesta) as risposta:
                if risposta.status_code != 200:
                    yield errore_evento(
                        "richiesta_non_valida" if risposta.status_code == 422 else "agente_errore",
                        f"L'agente ha risposto con codice {risposta.status_code}.",
                    )
                    return
                async for evento in leggi_eventi(risposta):
                    yield evento
    except (httpx.ConnectError, httpx.ConnectTimeout):
        yield errore_evento("agente_non_raggiungibile", "Il servizio dell'agente non risponde.")
    except httpx.ReadTimeout:
        yield errore_evento("agente_timeout", "L'agente non ha risposto in tempo.")
    except (httpx.HTTPError, json.JSONDecodeError):
        yield errore_evento("agente_errore", "Risposta dell'agente non leggibile.")


async def stato_agente(agente_url: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            risposta = await client.get(f"{agente_url}/stato")
            risposta.raise_for_status()
            return risposta.json()
    except (httpx.HTTPError, ValueError):
        return {"agente": "non_disponibile", "modello": "non_disponibile", "mcp": "non_disponibile", "ricerca": "non_disponibile"}
