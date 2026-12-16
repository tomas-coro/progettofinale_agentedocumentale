# Assistente agentico per la spesa e l'alimentazione (Traccia C)

Progetto finale ITS Alto Adriatico 2026/2027. Prototipo di assistente agentico con modello linguistico locale (LM Studio), strumenti esposti via MCP, recupero documentale (RAG, indice Chroma) sulle Linee guida CREA 2018 e catalogo prodotti da Open Food Facts, interfaccia web a conversazioni.

Scadenza di consegna: 16 dicembre 2026.

## Gruppo e responsabilità

| Persona | Ruolo | Cartelle |
|---|---|---|
| Tomas | Applicazione: interfaccia web, database conversazioni, integrazione con l'agente, Docker Compose | `frontend/`, `backend/`, `docker-compose.yml` |
| Syria | Agente e strumenti: grafo, istruzioni, server MCP, strumenti su dati e servizi | `agente/`, `strumenti/` |
| Jiawei | Documenti e retrieval: acquisizione, chunking, metadati, embedding, indicizzazione, strumento di ricerca | `retrieval/` |

## Come lavoriamo con Git

- `main`: il ramo che vede il docente. Ci si arriva solo da `dev`, quando la funzionalità funziona al 100%.
- `dev`: integrazione del lavoro di tutti.
- Un ramo per persona, creato da `dev`: `feature/app` (Tomas), `feature/agente` (Syria), `feature/retrieval` (Jiawei).
- Si torna in `dev` con una Pull Request, rivista da un altro membro del gruppo.
- Commit in italiano, formato Conventional Commits: `feat(ambito): descrizione`, `fix`, `docs`, `test`, `chore`. Un commit per ogni passo verificato.
- Mai nel repository: `.env`, chiavi, dati scaricati, pesi dei modelli.

## Architettura

```
Browser --> frontend --> backend --> agente --> LM Studio (sull'host)
                            |           |
                        database     server MCP (strumenti)
                      (PostgreSQL)      |
                                    indice Chroma (linee guida) + catalogo prodotti
```

Il front-end parla solo con il back-end. Il back-end salva le conversazioni e inoltra le domande all'agente. L'agente non è esposto all'esterno. I formati dei messaggi tra i componenti sono in [docs/contratti.md](docs/contratti.md): sono il punto di accordo fra i tre membri del gruppo e si modificano solo di comune accordo.

## Avvio

Serve Docker. Testato su Docker 29 (macOS e Windows 11). LM Studio deve girare sul computer, porta 1234, con il modello `gemma-4-e4b` caricato.

```bash
cp .env.example .env        # poi cambia POSTGRES_PASSWORD e DATABASE_URL (stessa password)
docker compose up -d --build
```

Apri http://localhost:8080. L'API del back-end con la documentazione OpenAPI è su http://127.0.0.1:8000/docs. Per fermare tutto: `docker compose down` (aggiungi `-v` per cancellare anche le conversazioni).

Il servizio `agente` è l'agente vero (`agente/`, LangGraph), che usa il servizio `mcp` (server MCP con catalogo, allergeni e ricerca nelle Linee guida). **Primo avvio:** la build scarica il modello di embedding (circa 2 GB) e il server MCP indicizza il PDF CREA. Su un portatile Windows senza GPU ci sono voluti circa 30 minuti. Nel frattempo l'interfaccia funziona già, ma le domande ricevono l'errore `strumento_non_disponibile` e `/api/stato` mostra `"mcp": "non_raggiungibile"`. Catalogo e indice restano nel volume `dati_mcp`, quindi gli avvii successivi sono rapidi. Per tornare all'agente finto (`agente-finto/`, senza LM Studio) basta cambiare in `docker-compose.yml` il `dockerfile` del servizio `agente` in `agente-finto/Dockerfile`.

## Test

Nessun test richiede LM Studio, database o rete:

```bash
cd backend && uv run pytest        # API, salvataggio, errori, streaming
cd frontend && uv run pytest       # pagine, componenti, sicurezza dei contenuti
```

### Catalogo prodotti da Open Food Facts

Con Docker il catalogo vero è attivo di default: durante la build del servizio `mcp` vengono scaricati da Open Food Facts circa 200 prodotti (serve internet, circa 30 secondi). Per usare i 12 prodotti inventati di prova, senza internet, scrivere `CATALOGO=prova` nel `.env` e lanciare `docker compose up -d --build`. Ogni catalogo ha il suo database nel volume (`catalogo_off.db`, `catalogo_prova.db`), quindi si passa dall'uno all'altro senza cancellare niente. Un catalogo già scaricato però non si aggiorna da solo: per riscaricarlo servono `docker compose build --no-cache mcp` e `docker compose down -v`.

Senza Docker il server parte con i 12 prodotti di prova (`server_mcp/dati/catalogo_prova.json`). Per usare prodotti veri si scarica il catalogo a mano (serve internet, circa un minuto):

```bash
python -m server_mcp.acquisizione_off --per-categoria 50 --uscita dati/catalogo_off.json
```

Scarica i prodotti venduti in Italia più scansionati di quattro categorie (biscotti, cereali, yogurt, bevande analcoliche) e scarta quelli senza codice a barre, nome o marca. I valori mancanti restano vuoti, mai stimati. Prova del 16/12/2026: 200 prodotti, 139 con gli ingredienti in italiano. Per gli altri la verifica degli allergeni risponde «non verificabile».

Poi si avvia il server MCP con `CATALOGO_JSON` che punta al file scaricato e con un `CATALOGO_DB` nuovo, perché il database esistente non viene ricreato:

```bash
CATALOGO_JSON=dati/catalogo_off.json CATALOGO_DB=dati/catalogo_off.db python -m server_mcp.server
```

La cartella `dati/` nella radice è esclusa da Git: i dati scaricati non vanno nel repository.

## Stato

| Componente | Stato |
|---|---|
| Contratti tra componenti | `condivisi/contratti.py` (di Syria, adottato il 1/12) e riassunto in `docs/contratti.md`; ricerca ancora da approvare con Jiawei |
| Interfaccia web | scheletro funzionante: conversazioni, streaming con Markdown formattato in tempo reale, schede prodotto, fonti, strumenti, errori, tema, gesture |
| Back-end e database | funzionanti con PostgreSQL |
| Agente e server MCP | agente vero e server MCP nel compose; provati dall'interfaccia con Gemma 4 E4B (domanda sugli allergeni e domanda sulle Linee guida con citazione) |
| Ingestion e retrieval | pipeline di Jiawei pronta nel ramo `feature/retrieval` (`retrieval/`: PDF, chunking, embedding e5-large, indice Chroma, ricerca con `LineeGuidaCREA`); collegata al server MCP (`cerca_linee_guida`). Limiti noti nel suo README |
| Docker Compose | 5 servizi: database, mcp (server MCP con l'indice Chroma incorporato), agente, back-end, front-end |

Limiti noti dell'interfaccia, da sistemare: i caratteri arrivano da Google Fonts (serve la rete).
