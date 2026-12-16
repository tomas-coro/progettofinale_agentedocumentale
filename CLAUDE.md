# Assistente agentico Traccia C (spesa e alimentazione)

Progetto di gruppo ITS, consegna 16/12/2026. Ruoli, architettura e regole Git: `README.md`.

## Principi
- **Mai una risposta sbagliata sugli allergeni.** Nel dubbio `non_verificabile`, mai `assente`. La verifica è codice deterministico (`server_mcp/server_mcp/allergeni.py`), non il modello.
- Niente fallback silenziosi: errori chiari e visibili, mai dati, valori o fonti inventati.
- Ogni componente deve poter essere spiegato da tutti i membri alla presentazione: codice semplice, nomi e commenti in italiano (il front-end ha regole sue, vedi `frontend/CLAUDE.md`).

## Mappa
| Cartella | Cosa | Chi |
|---|---|---|
| `condivisi/` | contratto dei dati (modelli Pydantic): **fonte di verità**; `docs/contratti.md` lo riassume | tutti |
| `agente/`, `server_mcp/` | grafo LangGraph, server MCP e strumenti, script Open Food Facts | Syria |
| `retrieval/` | ingestion e ricerca nelle Linee guida CREA 2018 (Chroma) | Jiawei |
| `frontend/`, `backend/`, `agente-finto/`, `docker-compose.yml` | interfaccia, back-end, compose | Tomas |

Non modificare la cartella di un collega senza dirglielo. Il contratto si cambia solo di comune accordo, e i nomi di campi ed eventi solo in `condivisi/condivisi/contratti.py`.

## Comandi
- Test di contratto, agente e server MCP, dalla radice: `.venv/Scripts/python -m pytest -q` (serve `pip install -e condivisi -e retrieval -e server_mcp -e agente pytest pytest-asyncio`).
- Test dell'app: `cd backend && uv run pytest`, `cd frontend && uv run pytest`.
- Tutto il sistema: `cp .env.example .env` (cambiare la password), `docker compose up -d --build`, poi http://localhost:8080.
- Catalogo vero da Open Food Facts: `python -m server_mcp.acquisizione_off` (vedi README).

## Ambiente e trappole note
- LM Studio gira sul computer, fuori da Docker (porta 1234, modello `gemma-4-e4b`). I test non lo usano mai: c'è un modello finto.
- Primo avvio del servizio `mcp`: circa 30 minuti di indicizzazione del PDF. Nel frattempo `/api/stato` mostra `mcp: non_raggiungibile` e le domande ricevono `strumento_non_disponibile`.
- Dopo una modifica a `agente/`, `server_mcp/` o `retrieval/` le immagini vanno ricostruite (`--build`), altrimenti gira il codice vecchio.
- `catalogo.db` e l'indice Chroma nel volume `dati_mcp` non si rigenerano da soli: cambiare `CATALOGO_DB` oppure `docker compose down -v`.
- Windows con Git Bash: `MSYS_NO_PATHCONV=1` davanti a `docker exec`/`docker cp` quando si passano percorsi come `/dati`.

## Git e documentazione
- Ramo personale creato da `dev` → Pull Request verso `dev` rivista da un altro membro → `main` solo da `dev`, a funzionalità completa.
- Commit in italiano, Conventional Commits, uno per passo verificato. Niente push senza conferma.
- Mai in Git: segreti, `.env`, dati scaricati (`/dati/` nella radice), pesi dei modelli.
- Comandi e istruzioni di avvio nel README solo dopo averli eseguiti davvero. Aggiornare README e documentazione a ogni passo concluso.
- Nessun dato personale verso servizi esterni (per esempio User-Agent generico per Open Food Facts).
