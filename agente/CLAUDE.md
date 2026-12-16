# Agente (LangGraph)

- Regole generali del progetto: `../CLAUDE.md`. Specifica: `../docs/superpowers/specs/2026-11-30-agente-design.md`.
- Tutti i testi (prompt, risposte fisse, avvisi, messaggi di errore) stanno solo in `agente/istruzioni.py`.
- Preferire nodi di solo codice quando il modello non serve. Gemma 4 E4B è piccolo: prompt brevi e regole numerate.
- Con lo streaming il testo è già sullo schermo: i controlli di `finalizza` possono solo aggiungere avvisi, mai riscrivere la risposta.
- Gli allergeni si aggiungono soltanto (reducer `unisci_allergeni`), con nomi canonici o `altro:<testo>`.
- Ogni errore diventa uno dei codici del contratto (`modello_non_raggiungibile`, `strumento_non_disponibile`, ...), mai un'eccezione verso l'API.
- Ogni nuovo percorso del grafo ha un test con `ModelloFinto` (`tests/finti.py`). Le prove con il modello vero sono separate e manuali.
