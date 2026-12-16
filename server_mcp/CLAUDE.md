# Server MCP e strumenti

- Regole generali del progetto: `../CLAUDE.md`. Formati dei risultati: `../condivisi/condivisi/contratti.py`.
- Ogni strumento risponde `{"esito": "ok", ...}` oppure `{"esito": "errore", "codice", "messaggio"}`. Gli errori normali (prodotto non trovato) sono risposte, non eccezioni; i guasti tecnici diventano `errore_interno` (`_al_sicuro` in `server.py`).
- Parametri semplici (stringhe, interi, liste di stringhe) e descrizioni brevi: il modello è piccolo.
- `verifica_allergeni` è deterministica: «assente» solo con allergeni riconosciuti e ingredienti compilati. Non aggiungere scorciatoie che rendano «assente» più facile.
- Il catalogo si crea da un JSON (`CATALOGO_JSON`, default `dati/catalogo_prova.json`): lo script `acquisizione_off.py` deve produrre lo stesso formato. I dati scaricati non vanno in Git; il JSON di prova resta per i test.
- La ricerca nelle linee guida è di Jiawei (`retrieval/`): qui si usa solo la sua interfaccia `cerca(query, direttiva, k)` e `direttive()`.
