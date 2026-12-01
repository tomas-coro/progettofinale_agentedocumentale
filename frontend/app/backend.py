import json
import uuid
from collections.abc import AsyncIterator

import httpx

from . import config

TIMEOUT = httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5.0)
TIMEOUT_STREAM = httpx.Timeout(connect=5.0, read=300.0, write=10.0, pool=5.0)


class BackendNonDisponibile(Exception):
    pass


class NonTrovata(Exception):
    pass


class Conflitto(Exception):
    pass


def _client(timeout=TIMEOUT) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url=config.BACKEND_URL, timeout=timeout)


async def _richiesta(metodo: str, percorso: str, **kwargs) -> httpx.Response:
    try:
        async with _client() as client:
            risposta = await client.request(metodo, percorso, **kwargs)
    except httpx.HTTPError as errore:
        raise BackendNonDisponibile(str(errore)) from errore
    if risposta.status_code == 404:
        raise NonTrovata(percorso)
    if risposta.status_code == 409:
        try:
            dettaglio = risposta.json().get("detail")
        except ValueError:
            dettaglio = None
        raise Conflitto(dettaglio or "Operazione non consentita")
    if risposta.status_code >= 500:
        raise BackendNonDisponibile(f"Il back-end ha risposto {risposta.status_code}")
    risposta.raise_for_status()
    return risposta


async def elenco() -> list[dict]:
    return (await _richiesta("GET", "/api/chat")).json()


async def cerca(q: str) -> list[dict]:
    return (await _richiesta("GET", "/api/chat/cerca", params={"q": q})).json()


async def leggi(conv_id: uuid.UUID) -> dict:
    return (await _richiesta("GET", f"/api/chat/{conv_id}")).json()


async def crea() -> dict:
    return (await _richiesta("POST", "/api/chat")).json()


async def elimina(conv_id: uuid.UUID) -> None:
    await _richiesta("DELETE", f"/api/chat/{conv_id}")


async def rinomina(conv_id: uuid.UUID, titolo: str) -> dict:
    return (await _richiesta("PATCH", f"/api/chat/{conv_id}", json={"titolo": titolo})).json()


async def imposta_allergeni(conv_id: uuid.UUID, allergeni: list[str]) -> list[str]:
    return (await _richiesta("PUT", f"/api/chat/{conv_id}/allergeni", json={"allergeni": allergeni})).json()["allergeni"]


async def fissa(conv_id: uuid.UUID, fissata: bool) -> dict:
    return (await _richiesta("PATCH", f"/api/chat/{conv_id}", json={"fissata": fissata})).json()


async def riordina_fissate(ids: list[str]) -> None:
    await _richiesta("PUT", "/api/chat/fissate/ordine", json={"ids": ids})


async def ripristina_molte(ids: list[str]) -> int:
    return (await _richiesta("POST", "/api/chat/cestino/ripristina", json={"ids": ids})).json()["eseguite"]


async def elimina_molte(ids: list[str]) -> int:
    return (await _richiesta("POST", "/api/chat/cestino/elimina", json={"ids": ids})).json()["eseguite"]


async def cestino() -> list[dict]:
    return (await _richiesta("GET", "/api/chat/cestino")).json()


async def ripristina(conv_id: uuid.UUID) -> dict:
    return (await _richiesta("POST", f"/api/chat/{conv_id}/ripristina")).json()


async def elimina_definitiva(conv_id: uuid.UUID) -> None:
    await _richiesta("DELETE", f"/api/chat/{conv_id}/definitiva")


async def stato() -> dict:
    try:
        return (await _richiesta("GET", "/api/stato")).json()
    except (BackendNonDisponibile, NonTrovata):
        return {"backend": "non_disponibile"}


async def invia_stream(conv_id: uuid.UUID, messaggio: str) -> AsyncIterator[bytes]:
    try:
        async with _client(TIMEOUT_STREAM) as client:
            async with client.stream("POST", f"/api/chat/{conv_id}/messaggi", json={"messaggio": messaggio}) as risposta:
                if risposta.status_code != 200:
                    yield _errore("richiesta_rifiutata", f"Il back-end ha rifiutato il messaggio ({risposta.status_code}).")
                    return
                async for blocco in risposta.aiter_bytes():
                    yield blocco
    except httpx.HTTPError:
        yield _errore("backend_non_raggiungibile", "Il back-end non risponde.")


def _errore(codice: str, messaggio: str) -> bytes:
    dati = json.dumps({"codice": codice, "messaggio": messaggio}, ensure_ascii=False)
    return f"event: errore\ndata: {dati}\n\n".encode()
