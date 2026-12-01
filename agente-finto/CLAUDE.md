# Agente finto

- Regole generali del progetto: `../CLAUDE.md`. Deve rispettare `../condivisi/contratti.py` (riassunto in `../docs/contratti.md`, sezione 2) e usarne i modelli, mai il contrario: se il contratto cambia, cambia questo servizio.
- Serve solo per sviluppo e prove. Non aggiungere logica vera (modello, ricerca): è compito dell'agente di Syria.
- Dati di esempio sempre riconoscibili come tali ("esempio", "simulata").
- Quando il contratto introduce campi nuovi (per esempio `allergeni_utente`), questo servizio deve restituirli, così il resto del sistema si prova senza l'agente vero.
