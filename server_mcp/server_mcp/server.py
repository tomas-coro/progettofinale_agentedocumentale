"""Server MCP: espone i tre strumenti all'agente via HTTP (streamable-http).

Avvio: `python -m server_mcp.server` → http://0.0.0.0:8000/mcp
Variabili d'ambiente (tutte facoltative):
- CATALOGO_DB: percorso del database SQLite (default `catalogo.db`);
- DATI_DIR: cartella con i JSON di prova (default la cartella `dati` del progetto);
- CATALOGO_JSON: JSON da cui creare il catalogo (default `catalogo_prova.json` in DATI_DIR;
  per i prodotti veri quello scritto da `python -m server_mcp.acquisizione_off`);
- PASSAGGIO_MAX_CARATTERI: lunghezza massima di un passaggio (default 1200).
La ricerca nelle linee guida usa l'indice creato da `python -m retrieval.ingest`
(variabili RAG_* e CHROMA_PATH: vedi retrieval/README.md).
"""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, Field

from condivisi.contratti import RisultatoErrore
from retrieval.linee_guida import LineeGuidaCREA
from server_mcp import strumenti as s
from server_mcp.catalogo import Catalogo, crea_db
from server_mcp.linee_guida import LineeGuidaProva

# Cartella `dati` accanto al pacchetto (vale quando il pacchetto è installato in modalità editable).
DATI_PREDEFINITI = Path(__file__).parents[1] / "dati"


def _al_sicuro(calcolo: Callable[[], BaseModel]) -> dict:
    """Esegue uno strumento e trasforma un suo crash in un errore `errore_interno`.

    Senza questa protezione FastMCP manderebbe il crash come errore generico,
    che l'agente non sa distinguere da argomenti sbagliati. Con il codice
    `errore_interno` l'agente capisce che è un guasto tecnico: riprova da solo
    e, se non basta, chiude il turno senza far correggere nulla al modello.
    """
    try:
        return calcolo().model_dump()
    except Exception as e:
        return RisultatoErrore(codice="errore_interno", messaggio=f"Errore interno del server: {e}").model_dump()


def crea_server(catalogo: Catalogo, ricerca: LineeGuidaCREA | LineeGuidaProva) -> FastMCP:
    """Crea il server e registra i tre strumenti.

    Il modello vede solo i parametri delle funzioni qui sotto: catalogo e
    ricerca vengono "agganciati" da fuori e restano invisibili.
    """
    # host 0.0.0.0: nel container il server deve accettare richieste dagli altri servizi.
    server = FastMCP("spesa", host="0.0.0.0", port=8000, streamable_http_path="/mcp")

    @server.tool(name="cerca_prodotto", description=s.DESCRIZIONE_CERCA_PRODOTTO)
    def cerca_prodotto(
        nome: Annotated[str | None, Field(description="Nome o marca del prodotto")] = None,
        codice_a_barre: Annotated[str | None, Field(description="Codice a barre, se noto")] = None,
        categoria: Annotated[str | None, Field(description="Categoria, es. biscotti")] = None,
    ) -> dict:
        return _al_sicuro(lambda: s.cerca_prodotto(catalogo, nome, codice_a_barre, categoria))

    @server.tool(name="verifica_allergeni", description=s.DESCRIZIONE_VERIFICA_ALLERGENI)
    def verifica_allergeni(
        codice_a_barre: Annotated[str, Field(description="Codice a barre da cerca_prodotto")],
        allergeni: Annotated[list[str], Field(description="Allergeni da verificare, es. ['arachidi']")],
    ) -> dict:
        return _al_sicuro(lambda: s.verifica_allergeni(catalogo, codice_a_barre, allergeni))

    @server.tool(name="cerca_linee_guida", description=s.DESCRIZIONE_CERCA_LINEE_GUIDA)
    def cerca_linee_guida(
        query: Annotated[str, Field(description="Domanda o parole chiave")],
        direttiva: Annotated[int | None, Field(description="Numero della direttiva (0-13, 0 = Introduzione), facoltativo")] = None,
        k: Annotated[int, Field(description="Numero di passaggi (massimo 8)")] = 4,
    ) -> dict:
        return _al_sicuro(lambda: s.cerca_linee_guida(ricerca, query, direttiva, k))

    return server


def main() -> None:
    """Prepara il catalogo di prova, carica l'indice delle linee guida e avvia il server."""
    cartella_dati = Path(os.environ.get("DATI_DIR", DATI_PREDEFINITI))
    percorso_db = Path(os.environ.get("CATALOGO_DB", "catalogo.db"))
    max_caratteri = int(os.environ.get("PASSAGGIO_MAX_CARATTERI", "1200"))

    percorso_json = Path(os.environ.get("CATALOGO_JSON", cartella_dati / "catalogo_prova.json"))

    crea_db(percorso_json, percorso_db)  # solo se il database non esiste già
    server = crea_server(Catalogo(percorso_db), LineeGuidaCREA(max_caratteri))
    print("Server MCP in ascolto su http://0.0.0.0:8000/mcp", flush=True)
    server.run(transport="streamable-http")


if __name__ == "__main__":
    main()
