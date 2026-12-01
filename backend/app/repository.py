import unicodedata
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Protocol

from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool


GIORNI_CESTINO = 30
LIMITE_FISSATE = 10
RICERCA_MAX_RISULTATI = 30
RICERCA_MAX_CORRISPONDENZE = 3
_CON_ACCENTI = "àáâäèéêëìíîïòóôöùúûüç"
_SENZA_ACCENTI = "aaaaeeeeiiiioooouuuuc"


def normalizza(testo: str) -> str:
    scomposto = unicodedata.normalize("NFD", testo.lower())
    return "".join(c for c in scomposto if not unicodedata.combining(c))


def _sql_norm(colonna: str) -> str:
    return f"translate(lower({colonna}), '{_CON_ACCENTI}', '{_SENZA_ACCENTI}')"


def _pattern_like(q: str) -> str:
    esc = normalizza(q).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{esc}%"


class LimiteFissate(Exception):
    pass


class OrdineNonValido(Exception):
    pass


class Repository(Protocol):
    async def avvia(self) -> None: ...
    async def chiudi(self) -> None: ...
    async def verifica(self) -> bool: ...
    async def crea_conversazione(self) -> dict: ...
    async def elenco(self) -> list[dict]: ...
    async def leggi(self, conv_id: uuid.UUID) -> dict | None: ...
    async def rinomina(self, conv_id: uuid.UUID, titolo: str) -> bool: ...
    async def imposta_fissata(self, conv_id: uuid.UUID, fissata: bool) -> bool: ...
    async def riordina_fissate(self, ids: list[uuid.UUID]) -> None: ...
    async def elimina(self, conv_id: uuid.UUID) -> bool: ...
    async def cestino(self) -> list[dict]: ...
    async def ripristina(self, conv_id: uuid.UUID) -> bool: ...
    async def elimina_definitiva(self, conv_id: uuid.UUID) -> bool: ...
    async def svuota_scaduti(self) -> int: ...
    async def cerca(self, q: str) -> list[dict]: ...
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
    async def imposta_prodotti_recenti(self, conv_id: uuid.UUID, prodotti: list[dict]) -> None: ...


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
            "prodotti_recenti": [],
            "creata_il": adesso,
            "aggiornata_il": adesso,
            "eliminata_il": None,
            "fissata_il": None,
            "posizione_fissata": None,
            "messaggi": [],
        }
        self.conversazioni[conv["id"]] = conv
        return _senza_messaggi(conv)

    async def elenco(self) -> list[dict]:
        await self.svuota_scaduti()
        attive = [c for c in self.conversazioni.values() if c["eliminata_il"] is None]
        return [_senza_messaggi(c) for c in sorted(attive, key=lambda c: c["aggiornata_il"], reverse=True)]

    async def leggi(self, conv_id: uuid.UUID) -> dict | None:
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is not None:
            return None
        return dict(conv, messaggi=list(conv["messaggi"]))

    async def rinomina(self, conv_id: uuid.UUID, titolo: str) -> bool:
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is not None:
            return False
        conv["titolo"] = titolo
        return True

    async def imposta_fissata(self, conv_id: uuid.UUID, fissata: bool) -> bool:
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is not None:
            return False
        if not fissata:
            conv["fissata_il"] = None
            conv["posizione_fissata"] = None
        elif conv["fissata_il"] is None:
            self._fissa_in_cima(conv, escludi=conv["id"], lancia=True)
        return True

    def _fissate_attive(self, escludi=None) -> list[dict]:
        return [
            c for i, c in self.conversazioni.items()
            if i != escludi and c["eliminata_il"] is None and c["fissata_il"] is not None
        ]

    def _fissa_in_cima(self, conv: dict, escludi, lancia: bool) -> None:
        altre = self._fissate_attive(escludi)
        if len(altre) >= LIMITE_FISSATE:
            if lancia:
                raise LimiteFissate()
            conv["fissata_il"] = None
            conv["posizione_fissata"] = None
            return
        conv["fissata_il"] = conv["fissata_il"] or _adesso()
        conv["posizione_fissata"] = min((c["posizione_fissata"] for c in altre), default=1) - 1

    async def riordina_fissate(self, ids: list[uuid.UUID]) -> None:
        attive = {c["id"]: c for c in self._fissate_attive()}
        if len(ids) != len(set(ids)) or set(ids) != set(attive):
            raise OrdineNonValido()
        for posizione, conv_id in enumerate(ids):
            attive[conv_id]["posizione_fissata"] = posizione

    async def elimina(self, conv_id: uuid.UUID) -> bool:
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is not None:
            return False
        conv["eliminata_il"] = _adesso()
        return True

    async def cestino(self) -> list[dict]:
        await self.svuota_scaduti()
        nel_cestino = [c for c in self.conversazioni.values() if c["eliminata_il"] is not None]
        return [_senza_messaggi(c) for c in sorted(nel_cestino, key=lambda c: c["eliminata_il"], reverse=True)]

    async def ripristina(self, conv_id: uuid.UUID) -> bool:
        await self.svuota_scaduti()
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is None:
            return False
        conv["eliminata_il"] = None
        if conv["fissata_il"] is not None:
            self._fissa_in_cima(conv, escludi=conv_id, lancia=False)
        return True

    async def elimina_definitiva(self, conv_id: uuid.UUID) -> bool:
        conv = self.conversazioni.get(conv_id)
        if not conv or conv["eliminata_il"] is None:
            return False
        del self.conversazioni[conv_id]
        return True

    async def svuota_scaduti(self) -> int:
        limite = _adesso() - timedelta(days=GIORNI_CESTINO)
        scaduti = [i for i, c in self.conversazioni.items() if c["eliminata_il"] is not None and c["eliminata_il"] < limite]
        for i in scaduti:
            del self.conversazioni[i]
        return len(scaduti)

    async def cerca(self, q: str) -> list[dict]:
        await self.svuota_scaduti()
        ago = normalizza(q)
        trovate = []
        for conv in self.conversazioni.values():
            nel_titolo = ago in normalizza(conv["titolo"])
            corrisp = [
                {"id": m["id"], "ruolo": m["ruolo"], "contenuto": m["contenuto"]}
                for m in conv["messaggi"]
                if ago in normalizza(m["contenuto"])
            ]
            if nel_titolo or corrisp:
                trovate.append((conv, nel_titolo, corrisp[:RICERCA_MAX_CORRISPONDENZE]))
        trovate.sort(key=lambda t: t[0]["aggiornata_il"], reverse=True)
        trovate.sort(key=lambda t: (t[0]["eliminata_il"] is not None, not t[1]))
        return [
            {**_senza_messaggi(conv), "nel_titolo": nel_titolo, "corrispondenze": corrisp}
            for conv, nel_titolo, corrisp in trovate[:RICERCA_MAX_RISULTATI]
        ]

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

    async def imposta_prodotti_recenti(self, conv_id: uuid.UUID, prodotti: list[dict]) -> None:
        self.conversazioni[conv_id]["prodotti_recenti"] = list(prodotti)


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
        await self.svuota_scaduti()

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
        await self.svuota_scaduti()
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "SELECT * FROM conversazioni WHERE eliminata_il IS NULL ORDER BY aggiornata_il DESC"
            )
            return await cur.fetchall()

    async def leggi(self, conv_id: uuid.UUID) -> dict | None:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "SELECT * FROM conversazioni WHERE id = %s AND eliminata_il IS NULL", (conv_id,)
            )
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
            cur = await conn.execute(
                "UPDATE conversazioni SET titolo = %s WHERE id = %s AND eliminata_il IS NULL", (titolo, conv_id)
            )
            return cur.rowcount > 0

    async def imposta_fissata(self, conv_id: uuid.UUID, fissata: bool) -> bool:
        async with self.pool.connection() as conn:
            async with conn.transaction():
                cur = await conn.execute(
                    "SELECT fissata_il FROM conversazioni WHERE id = %s AND eliminata_il IS NULL FOR UPDATE", (conv_id,)
                )
                riga = await cur.fetchone()
                if not riga:
                    return False
                if not fissata:
                    await conn.execute(
                        "UPDATE conversazioni SET fissata_il = NULL, posizione_fissata = NULL WHERE id = %s", (conv_id,)
                    )
                    return True
                if riga["fissata_il"] is not None:
                    return True
                n, minimo = await self._fissate_attive(conn, conv_id)
                if n >= LIMITE_FISSATE:
                    raise LimiteFissate()
                await conn.execute(
                    "UPDATE conversazioni SET fissata_il = now(), posizione_fissata = %s WHERE id = %s",
                    (minimo - 1, conv_id),
                )
                return True

    async def _fissate_attive(self, conn, escludi: uuid.UUID) -> tuple[int, int]:
        cur = await conn.execute(
            """SELECT count(*) AS n, COALESCE(min(posizione_fissata), 1) AS minimo FROM conversazioni
               WHERE eliminata_il IS NULL AND fissata_il IS NOT NULL AND id <> %s""",
            (escludi,),
        )
        riga = await cur.fetchone()
        return riga["n"], riga["minimo"]

    async def riordina_fissate(self, ids: list[uuid.UUID]) -> None:
        async with self.pool.connection() as conn:
            async with conn.transaction():
                cur = await conn.execute(
                    "SELECT id FROM conversazioni WHERE eliminata_il IS NULL AND fissata_il IS NOT NULL FOR UPDATE"
                )
                attive = {riga["id"] for riga in await cur.fetchall()}
                if len(ids) != len(set(ids)) or set(ids) != attive:
                    raise OrdineNonValido()
                for posizione, conv_id in enumerate(ids):
                    await conn.execute(
                        "UPDATE conversazioni SET posizione_fissata = %s WHERE id = %s", (posizione, conv_id)
                    )

    async def elimina(self, conv_id: uuid.UUID) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "UPDATE conversazioni SET eliminata_il = now() WHERE id = %s AND eliminata_il IS NULL", (conv_id,)
            )
            return cur.rowcount > 0

    async def cestino(self) -> list[dict]:
        await self.svuota_scaduti()
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "SELECT * FROM conversazioni WHERE eliminata_il IS NOT NULL ORDER BY eliminata_il DESC"
            )
            return await cur.fetchall()

    async def ripristina(self, conv_id: uuid.UUID) -> bool:
        await self.svuota_scaduti()
        async with self.pool.connection() as conn:
            async with conn.transaction():
                cur = await conn.execute(
                    "UPDATE conversazioni SET eliminata_il = NULL WHERE id = %s AND eliminata_il IS NOT NULL RETURNING fissata_il",
                    (conv_id,),
                )
                riga = await cur.fetchone()
                if not riga:
                    return False
                if riga["fissata_il"] is not None:
                    n, minimo = await self._fissate_attive(conn, conv_id)
                    if n >= LIMITE_FISSATE:
                        await conn.execute(
                            "UPDATE conversazioni SET fissata_il = NULL, posizione_fissata = NULL WHERE id = %s", (conv_id,)
                        )
                    else:
                        await conn.execute(
                            "UPDATE conversazioni SET posizione_fissata = %s WHERE id = %s", (minimo - 1, conv_id)
                        )
                return True

    async def elimina_definitiva(self, conv_id: uuid.UUID) -> bool:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM conversazioni WHERE id = %s AND eliminata_il IS NOT NULL", (conv_id,)
            )
            return cur.rowcount > 0

    async def svuota_scaduti(self) -> int:
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                "DELETE FROM conversazioni WHERE eliminata_il < now() - make_interval(days => %s)", (GIORNI_CESTINO,)
            )
            return cur.rowcount

    async def cerca(self, q: str) -> list[dict]:
        await self.svuota_scaduti()
        pattern = _pattern_like(q)
        titolo = _sql_norm("c.titolo")
        testo = _sql_norm("m.contenuto")
        async with self.pool.connection() as conn:
            cur = await conn.execute(
                f"""SELECT c.*, ({titolo} LIKE %(p)s) AS nel_titolo FROM conversazioni c
                    WHERE {titolo} LIKE %(p)s
                       OR EXISTS (SELECT 1 FROM messaggi m WHERE m.conversazione_id = c.id AND {testo} LIKE %(p)s)
                    ORDER BY (c.eliminata_il IS NOT NULL), nel_titolo DESC, c.aggiornata_il DESC
                    LIMIT %(n)s""",
                {"p": pattern, "n": RICERCA_MAX_RISULTATI},
            )
            conversazioni = await cur.fetchall()
            if not conversazioni:
                return []
            cur = await conn.execute(
                f"""SELECT m.id, m.conversazione_id, m.ruolo, m.contenuto FROM messaggi m
                    WHERE m.conversazione_id = ANY(%(ids)s) AND {testo} LIKE %(p)s
                    ORDER BY m.creato_il, m.id""",
                {"ids": [c["id"] for c in conversazioni], "p": pattern},
            )
            per_conv: dict[uuid.UUID, list[dict]] = {}
            for m in await cur.fetchall():
                lista = per_conv.setdefault(m["conversazione_id"], [])
                if len(lista) < RICERCA_MAX_CORRISPONDENZE:
                    lista.append({"id": m["id"], "ruolo": m["ruolo"], "contenuto": m["contenuto"]})
            for c in conversazioni:
                c["corrispondenze"] = per_conv.get(c["id"], [])
            return conversazioni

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

    async def imposta_prodotti_recenti(self, conv_id: uuid.UUID, prodotti: list[dict]) -> None:
        async with self.pool.connection() as conn:
            await conn.execute(
                "UPDATE conversazioni SET prodotti_recenti = %s WHERE id = %s", (Jsonb(prodotti), conv_id)
            )
