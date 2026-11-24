# Agente finto

Servizio che rispetta il contratto dell'agente (`docs/contratti.md`, sezione 2) con risposte di esempio. Serve a sviluppare e provare interfaccia e back-end senza LM Studio. Syria lo sostituisce con l'agente vero cambiando solo `build: ./agente-finto` in `docker-compose.yml`.

## Come risponde

| Domanda contiene | Risposta |
|---|---|
| "allerg", "guscio", "glutine", "biscott" | testo con una scheda prodotto, esiti allergeni (anche "non verificabile"), una fonte, due strumenti |
| "errore" | evento `errore` (modello non raggiungibile) |
| altro | risposta con elenco, una fonte, uno strumento |

**Allergeni dell'utente.** Il campo `allergeni_utente` della richiesta viene aggiornato a ogni turno e restituito (in `/chat` e nell'evento `fine`). Riconosce quattro allergeni: frutta a guscio, glutine, latte, uova. Un messaggio con "allergico" (o "intollerante", "celiaco") più il nome dell'allergene lo aggiunge; "non sono più allergico a ..." lo ritira. È un riconoscimento a parole chiave, solo per provare il flusso: l'agente vero usa il modello.

Gli eventi SSE (`strumento_inizio`, `strumento_fine`, `token`, `fonti`, `schede_prodotto`, `fine`) arrivano nell'ordine del contratto, una parola alla volta con una pausa di 0,03 secondi. Il servizio è sulla porta 8001 dentro la rete Docker e non è pubblicato fuori.

I dati sono inventati: non sono prodotti reali né linee guida reali.
