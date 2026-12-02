# Agente finto

Servizio che rispetta il contratto dell'agente (`condivisi/contratti.py`, riassunto in `docs/contratti.md`, sezione 2) con risposte di esempio. Serve a sviluppare e provare interfaccia e back-end senza LM Studio. Syria lo sostituisce con l'agente vero cambiando solo il blocco `build:` del servizio `agente` in `docker-compose.yml`.

## Come risponde

| Domanda contiene | Risposta |
|---|---|
| "allerg", "guscio", "glutine", "biscott" | testo con una scheda prodotto, esiti solo per gli allergeni dichiarati, un avviso se ne contiene uno, due strumenti |
| "errore" | evento `errore` (modello non raggiungibile) |
| altro | risposta con elenco, una fonte (`[Direttiva 6, p. 84]`), uno strumento |

**Allergeni dell'utente.** Il campo `allergeni_utente` della richiesta viene aggiornato a ogni turno e restituito (nell'evento `fine`). Restituisce anche `prodotti_recenti`. Riconosce cinque allergeni: frutta a guscio, glutine, latte, uova, arachidi. Un messaggio con "allergico" (o "intollerante", "celiaco") più il nome dell'allergene lo aggiunge; "non sono più allergico a ..." lo ritira. È un riconoscimento a parole chiave, solo per provare il flusso: l'agente vero usa il modello.

Gli eventi SSE (`strumento_inizio`, `strumento_fine`, `token`, `fonti`, `fine`; le schede stanno dentro `fine`) arrivano nell'ordine del contratto, una parola alla volta con una pausa di 0,03 secondi. Il servizio è sulla porta 8001 dentro la rete Docker e non è pubblicato fuori.

I dati sono inventati: non sono prodotti reali né linee guida reali.

Si costruisce dalla radice del repository (`build.context: .`) perché installa `condivisi/`. Stato: `GET /salute`.
