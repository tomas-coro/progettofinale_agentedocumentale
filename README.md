# Assistente agentico per la spesa e l'alimentazione (Traccia C)

Progetto finale ITS Alto Adriatico 2026/2027. Prototipo di assistente agentico con modello linguistico locale (LM Studio), strumenti esposti via MCP, recupero documentale (RAG) sulle Linee guida CREA 2018 e catalogo prodotti da Open Food Facts, interfaccia web a conversazioni.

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
                                    Qdrant + catalogo prodotti
```

Il front-end parla solo con il back-end. Il back-end salva le conversazioni e inoltra le domande all'agente. L'agente non è esposto all'esterno. I formati dei messaggi tra i componenti sono in [docs/contratti.md](docs/contratti.md): sono il punto di accordo fra i tre membri del gruppo e si modificano solo di comune accordo.

## Avvio

Da completare man mano che i componenti vengono consegnati. Obiettivo: `docker compose up` avvia tutto, partendo da `.env.example` copiato in `.env`.

## Stato

| Componente | Stato |
|---|---|
| Contratti tra componenti | bozza in `docs/contratti.md` |
| Interfaccia web | da iniziare |
| Back-end e database | da iniziare |
| Agente e server MCP | da iniziare |
| Ingestion e retrieval | da iniziare |
| Docker Compose | da iniziare |
