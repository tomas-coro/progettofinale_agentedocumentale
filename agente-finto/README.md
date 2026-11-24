# Agente finto

Servizio che rispetta il contratto dell'agente (`docs/contratti.md`, sezione 2) con risposte di esempio. Serve a sviluppare e provare interfaccia e back-end senza LM Studio. Syria lo sostituisce con l'agente vero cambiando solo `build: ./agente-finto` in `docker-compose.yml`.

## Come risponde

| Domanda contiene | Risposta |
|---|---|
| "allerg", "guscio", "glutine", "biscott" | testo con una scheda prodotto, esiti allergeni (anche "non verificabile"), una fonte, due strumenti |
| "errore" | evento `errore` (modello non raggiungibile) |
| altro | risposta con elenco, una fonte, uno strumento |

Gli eventi SSE (`strumento_inizio`, `strumento_fine`, `token`, `fonti`, `schede_prodotto`, `fine`) arrivano nell'ordine del contratto, una parola alla volta con una pausa di 0,03 secondi. Il servizio è sulla porta 8001 dentro la rete Docker e non è pubblicato fuori.

I dati sono inventati: non sono prodotti reali né linee guida reali.
