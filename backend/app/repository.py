import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool


class Repository(Protocol):
    async def avvia(self) -> None: ...
    async def chiudi(self) -> None: ...
    async def verifica(self) -> bool: ...
    async def crea_conversazione(self) -> dict: ...
    async def elenco(self) -> list[dict]: ...
    async def leggi(self, conv_id: uuid.UUID) -> dict | None: ...
    async def rinomina(self, conv_id: uuid.UUID, titolo: str) -> bool: ...
    async def elimina(self, conv_id: uuid.UUID) -> bool: ...
    async def aggiungi_messaggio(
        self,
        conv_id: uuid.UUID,
        ruolo: str,
        contenuto: str,
        fonti: list | None = None,
        strumenti: list | None = None,
        schede_prodotto: list | None = None,
        errore: bool = False,
    ) -> dict: ...
    async def imposta_riassunto(self, conv_id: uuid.UUID, riassunto: str | None) -> None: ...
    async def imposta_allergeni(self, conv_id: uuid.UUID, allergeni: list[str]) -> None: ...


def _adesso() -> datetime:
    return datetime.now(timezone.utc)


class RepositoryMemoria:
    def __init__(self) -> None:
        self.conversazioni: dict[uuid.UUID, dict] = {}

    async def avvia(self) -> None:
        pass

    async def chiudi(self) -> None:
        pass

    async def verifica(self) -> bool:
        return True

    async def crea_conversazione(self) -> dict:
        adesso = _adesso()
        conv = {
            "id": uuid.uuid4(),
            "titolo": "",
            "riassunto": None,
            "allergeni_utente": [],
            "creata_il": adesso,
            "aggiornata_il": adesso,
            "messaggi": [],
        }
        self.conversazioni[conv["id"]] = conv
        return _senza_messaggi(conv)

    async def elenco(self) -> list[dict]:
        ordinate = sorted(self.conversazioni.values(), key=lambda c: c["aggiornata_il"], reverse=True)
        return [_senza_messaggi(c) for c in ordinate]

    async def leggi(self, conv_id: uuid.UUID) -> dict | None:
        conv = self.conversazioni.get(conv_id)
        return dict(conv, messaggi=list(conv["messaggi"])) if conv else None

    async def rinomina(self, conv_id: uuid.UUID, titolo: str) -> bool:
        conv = self.conversazioni.get(conv_id)
        if not conv:
            return False
        conv["titolo"] = titolo
        return True

    async def elimina(self, conv_id: uuid.UUID) -> bool:
        return self.conversazioni.pop(conv_id, None) is not None

    async def aggiungi_messaggio(
        self, conv_id, ruolo, contenuto, fonti=None, strumenti=None, schede_prodotto=None, errore=False
    ) -> dict:
        conv = self.conversazioni[conv_id]
        messaggio = {
            "id": uuid.uuid4(),
            "conversazione_id": conv_id,
            "ruolo": ruolo,
            "contenuto": contenuto,
            "fonti": fonti or [],
            "strumenti": strumenti or [],
            "schede_prodotto": schede_prodotto or [],
            "errore": errore,
            "creato_il": _adesso(),
        }
        conv["messaggi"].append(messaggio)
        conv["aggiornata_il"] = messaggio["creato_il"]
        if ruolo == "utente" and not conv["titolo"]:
            conv["titolo"] = titolo_da_messaggio(contenuto)
        return messaggio

    async def imposta_riassunto(self, conv_id: uuid.UUID, riassunto: str | None) -> None:
        self.conversazioni[conv_id]["riassunto"] = riassunto

    async def imposta_allergeni(self, conv_id: uuid.UUID, allergeni: list[str]) -> None:
        self.conversazioni[conv_id]["allergeni_utente"] = list(allergeni)


def _senza_messaggi(conv: dict) -> dict:
    return {k: v for k, v in conv.items() if k != "messaggi"}


def titolo_da_messaggio(contenuto: str) -> str:
    una_riga = " ".join(contenuto.split())
    return una_riga if len(una_riga) <= 60 else una_riga[:57].rstrip() + "..."


class RepositoryPostgres:
    def __init__(self, database_url: str, schema_path: Path) -> None:
        self.pool = AsyncConnectionPool(database_url, open=False, kwargs={"row_factory": dict_row})
        self.schema_path = schema_path

    async def avvia(self) -> None:
        await self.pool.open(wait=True, timeout=30)
        async with self.pool.connection() as conn:
            await conn.execute(self.schema_path.read_text())

    async def chiudi(self) -> None:
        await self.pool.close()

    async def verifica(self) -> bool:
        try:
            async with self.pool.connection() as conn:
                await conn.execute("SELECT 1")
            return True
        except Exception:
            return False

    async def crea_conversazione(self) -> dict:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "INSERT INTO conversazioni (id) VALUES (%s) RETURNING *", (uuid.uuid4(),)
            )
            return await cur.fetchone()

    async def elenco(self) -> list[dict]:
        async with self.pool.connection() as conn:
            cur = await conn.execute("SELECT * FROM conversazioni ORDER BY aggiornata_il DESC")
            return await cur.fetchall()

    async def leggi(self, conv_id: uuid.UUID) -> dict | None:
        async with self.pool.connection() as conn:
            cur = await conn.execute("SELECT * FROM conversazioni WHERE id = %s", (conv_id,))
            conv = await cur.fetchone()
            if not conv:
                return None
            cur = await conn.execute(
                "SELECT * FROM messaggi WHERE conversazione_id = %s ORDER BY creato_il, id", (conv_id,)
            )
            conv["messaggi"] = await cur.fetchall()
            return conv

    async def rinomina(self, conv_id: uuid.UUID, titolo: str) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute("UPDATE conversazioni SET titolo = %s WHERE id = %s", (titolo, conv_id))
            return cur.rowcount > 0

    async def elimina(self, conv_id: uuid.UUID) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute("DELETE FROM conversazioni WHERE id = %s", (conv_id,))
            return cur.rowcount > 0

    async def aggiungi_messaggio(
        self, conv_id, ruolo, contenuto, fonti=None, strumenti=None, schede_prodotto=None, errore=False
    ) -> dict:
        async with self.pool.connection() as conn:
            async with conn.transaction():
                cur = await conn.execute(
                    """INSERT INTO messaggi
                       (id, conversazione_id, ruolo, contenuto, fonti, strumenti, schede_prodotto, errore)
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                    (
                        uuid.uuid4(), conv_id, ruolo, contenuto,
                        Jsonb(fonti or []), Jsonb(strumenti or []), Jsonb(schede_prodotto or []), errore,
                    ),
                )
                messaggio = await cur.fetchone()
                await conn.execute(
                    "UPDATE conversazioni SET aggiornata_il = now() WHERE id = %s", (conv_id,)
                )
                if ruolo == "utente":
                    await conn.execute(
                        "UPDATE conversazioni SET titolo = %s WHERE id = %s AND titolo = ''",
                        (titolo_da_messaggio(contenuto), conv_id),
                    )
                return messaggio

    async def imposta_riassunto(self, conv_id: uuid.UUID, riassunto: str | None) -> None:
        async with self.pool.connection() as conn:
            await conn.execute("UPDATE conversazioni SET riassunto = %s WHERE id = %s", (riassunto, conv_id))

    async def imposta_allergeni(self, conv_id: uuid.UUID, allergeni: list[str]) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(
                "UPDATE conversazioni SET allergeni_utente = %s WHERE id = %s", (Jsonb(allergeni), conv_id)
            )
