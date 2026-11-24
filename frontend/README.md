# Front-end (Tomas)

Interfaccia web: pagine renderizzate dal server (FastAPI + Jinja + HTMX) e poco JavaScript per streaming, gesture e tema. Parla solo con l'API del back-end.

## Cosa fa

- Elenco conversazioni a sinistra, conversazione a destra, nuova conversazione, eliminazione (cestino o trascinamento).
- Risposte in streaming: il Markdown si forma mentre arriva (markdown-it nel browser), poi compaiono schede prodotto, fonti e pannello strumenti.
- Stati di attesa, errore con "Riprova" e conversazione vuota con domande di esempio.
- Tema chiaro e scuro, menu a cassetto su schermi stretti.

## File

| File | Contenuto |
|---|---|
| `app/main.py` | pagine, `/c/{id}/invia` (inoltro dello stream), `/render/fonti` e `/render/schede` |
| `app/backend.py` | client dell'API del back-end |
| `app/formati.py` | filtri dei template: Markdown, date, valori nutrizionali, allergeni |
| `app/templates/` | pagine e componenti (`_scheda.html`, `_fonti.html`, `_messaggio.html`) |
| `app/static/app.js` | invio, streaming, gesture, tema |
| `app/static/app.css` | stili |
| `app/static/markdown-it.min.js` | markdown-it 14.1.0, copia locale (funziona senza rete) |

## Test

```bash
cd frontend && uv run pytest
```

Non servono back-end né rete. L'aspetto si controlla nel browser: `docker compose up -d --build` e http://localhost:8080.

## Limiti noti

Rinomina senza pulsante, eliminazione senza "Annulla", font da Google Fonts (serve la rete), mobile non provato su telefono vero.
