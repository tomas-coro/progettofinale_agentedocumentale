# Back-end (Tomas)

API HTTP che salva conversazioni e messaggi in PostgreSQL e fa da ponte tra il front-end e l'agente. Il front-end conosce solo questa API.

## Cosa fa

- Conversazioni: crea, elenca (dalla più recente), legge, rinomina, elimina.
- Invio di un messaggio: salva il messaggio dell'utente, chiama l'agente in streaming, inoltra gli eventi SSE al front-end e salva la risposta (con fonti, strumenti e schede prodotto) a flusso concluso.
- Errori: se l'agente fallisce, salva un messaggio di errore nella conversazione, così la conversazione resta utilizzabile.
- Stato: `GET /api/stato` controlla database, agente e modello.

Elenco completo di percorsi, formati ed errori: `docs/contratti.md` (sezione 3). Documentazione generata: http://127.0.0.1:8000/docs.

## File

| File | Contenuto |
|---|---|
| `app/main.py` | endpoint e flusso di streaming |
| `app/repository.py` | accesso a PostgreSQL |
| `app/agente.py` | client dell'agente e lettura degli eventi SSE |
| `app/modelli.py` | modelli Pydantic di richieste e risposte |
| `app/config.py` | variabili d'ambiente |
| `schema.sql` | schema del database (senza Alembic: le colonne aggiunte dopo hanno un `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, così i database esistenti si aggiornano da soli) |

## Configurazione

`DATABASE_URL`, `AGENTE_URL` (predefinito `http://agente:8001`). Si impostano nel file `.env` della radice.

## Test

```bash
cd backend && uv run pytest
```

Non servono database, rete né LM Studio.
