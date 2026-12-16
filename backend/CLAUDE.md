# Back-end

- Regole generali del progetto: `../CLAUDE.md`. Contratti: `../docs/contratti.md`, non modificarli senza accordo del gruppo.
- Stack: FastAPI, PostgreSQL, httpx. Gestione pacchetti con uv (`uv run pytest`).
- Il messaggio dell'utente si salva prima di chiamare l'agente. La risposta si salva a flusso concluso. Se l'agente fallisce si salva un messaggio di errore.
- Nessun fallback silenzioso: ogni errore diventa un evento `errore` con codice e messaggio leggibile.
- Schema del database in `schema.sql`. Se cambia, aggiorna anche la sezione 4 di `docs/contratti.md`.
- I test non devono richiedere database o agente reali.
