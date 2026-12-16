"""Catalogo prodotti di prova salvato in un database SQLite.

Il database viene generato a partire da un file JSON (dati inventati) la prima
volta che serve. Lo script vero di Open Food Facts dovrà produrre la stessa
tabella `prodotti`, così il resto del codice non cambia.
"""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from condivisi.contratti import Prodotto, ValoriNutrizionali

# Schema della tabella (specifica 6.6). I tag sono liste salvate come testo JSON.
SCHEMA = """
CREATE TABLE prodotti (
    codice_a_barre TEXT PRIMARY KEY,
    nome           TEXT NOT NULL,
    marca          TEXT NOT NULL,
    categoria      TEXT NOT NULL,
    nutriscore     TEXT,
    energia_kcal   REAL,
    grassi         REAL,
    zuccheri       REAL,
    sale           REAL,
    proteine       REAL,
    ingredienti    TEXT,
    allergens_tags TEXT NOT NULL,
    traces_tags    TEXT NOT NULL
)
"""

# Ordine delle colonne, usato per l'inserimento.
COLONNE = [
    "codice_a_barre", "nome", "marca", "categoria", "nutriscore",
    "energia_kcal", "grassi", "zuccheri", "sale", "proteine",
    "ingredienti", "allergens_tags", "traces_tags",
]


def crea_db(percorso_json: Path, percorso_db: Path) -> None:
    """Crea il database dal JSON, ma solo se non esiste già."""
    if percorso_db.exists():
        return

    prodotti = json.loads(percorso_json.read_text(encoding="utf-8"))
    percorso_db.parent.mkdir(parents=True, exist_ok=True)

    # Scriviamo prima in un file temporaneo e poi lo rinominiamo: se qualcosa
    # va storto a metà non resta un database incompleto che verrebbe riusato.
    temporaneo = percorso_db.with_name(percorso_db.name + ".tmp")
    temporaneo.unlink(missing_ok=True)
    with closing(sqlite3.connect(temporaneo)) as conn:
        conn.execute(SCHEMA)
        righe = []
        for p in prodotti:
            riga = dict(p)
            riga["allergens_tags"] = json.dumps(p.get("allergens_tags", []))
            riga["traces_tags"] = json.dumps(p.get("traces_tags", []))
            righe.append([riga.get(c) for c in COLONNE])
        segnaposto = ", ".join("?" for _ in COLONNE)
        conn.executemany(
            f"INSERT INTO prodotti ({', '.join(COLONNE)}) VALUES ({segnaposto})", righe
        )
        conn.commit()
    temporaneo.replace(percorso_db)


def _a_dict(riga: sqlite3.Row) -> dict:
    """Converte una riga SQLite in dizionario, decodificando i tag JSON in liste."""
    d = dict(riga)
    d["allergens_tags"] = json.loads(d["allergens_tags"])
    d["traces_tags"] = json.loads(d["traces_tags"])
    return d


def _escape_like(testo: str) -> str:
    """Neutralizza i caratteri speciali di LIKE (% e _) scritti dall'utente."""
    return testo.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class Catalogo:
    """Accesso in sola lettura al catalogo prodotti."""

    def __init__(self, percorso_db: Path):
        self.percorso_db = percorso_db

    def _query(self, sql: str, parametri: list) -> list[dict]:
        # Una connessione per ogni richiesta: semplice e sicuro anche con più richieste insieme.
        with closing(sqlite3.connect(self.percorso_db)) as conn:
            conn.row_factory = sqlite3.Row
            return [_a_dict(r) for r in conn.execute(sql, parametri).fetchall()]

    def per_codice(self, codice: str) -> dict | None:
        """Restituisce il prodotto con quel codice a barre, oppure None."""
        risultati = self._query("SELECT * FROM prodotti WHERE codice_a_barre = ?", [codice])
        return risultati[0] if risultati else None

    def cerca_per_nome(self, nome: str, categoria: str | None = None) -> list[dict]:
        """Cerca i prodotti il cui nome o marca contiene il testo, senza badare alle maiuscole.

        Nota: lower() di SQLite gestisce solo le lettere senza accento; per i
        nostri nomi di prodotto è sufficiente.
        """
        modello = f"%{_escape_like(nome.strip().lower())}%"
        sql = (
            "SELECT * FROM prodotti "
            "WHERE (lower(nome) LIKE ? ESCAPE '\\' OR lower(marca) LIKE ? ESCAPE '\\')"
        )
        parametri: list = [modello, modello]
        if categoria is not None:
            sql += " AND lower(categoria) = ?"
            parametri.append(categoria.strip().lower())
        sql += " ORDER BY nome"
        return self._query(sql, parametri)


def a_prodotto(riga: dict) -> Prodotto:
    """Trasforma una riga del catalogo nel modello `Prodotto` del contratto."""
    return Prodotto(
        codice_a_barre=riga["codice_a_barre"],
        nome=riga["nome"],
        marca=riga["marca"],
        categoria=riga["categoria"],
        nutriscore=riga["nutriscore"],
        valori_100g=ValoriNutrizionali(
            energia_kcal=riga["energia_kcal"],
            grassi=riga["grassi"],
            zuccheri=riga["zuccheri"],
            sale=riga["sale"],
            proteine=riga["proteine"],
        ),
    )
