# Design dell'interfaccia web

Direzione scelta: **Dispensa fresca**. Mockup di riferimento: `mockups/01-interfaccia-assistente.html` (aprire nel browser, tab "Dispensa fresca"). I dati nel mockup sono di esempio, non reali.

## Principi

- Desktop first, responsive. Sotto i 760 px il menu delle conversazioni diventa un cassetto.
- Deve sembrare una web app, non un sito: niente zoom accidentale, niente ricarica con lo scorrimento verso il basso, scorrimento solo dentro l'area dei messaggi.
- Funzionare prima di tutto: ogni stato (attesa, errore, vuoto) è progettato, non solo quello "pieno".
- Tema chiaro e scuro con interruttore, scelta ricordata dal browser.

## Identità

| Elemento | Scelta |
|---|---|
| Titoli | Young Serif |
| Testo | Archivo |
| Numeri e codici | IBM Plex Mono |
| Accento | verde `#2f6b3a` (chiaro), `#7cc48a` (scuro) |
| Sfondo | `#eef2e6` (chiaro), `#111a13` (scuro) |
| Superfici | `#fbfcf7` e `#e3e9d6` (chiaro), `#1a251c` e `#162018` (scuro) |

Il colore ha un ruolo: il verde indica azione e conversazione attiva. Rosso, giallo e verde compaiono solo per allergeni e Nutri-Score.

## Componenti

- **Conversazioni:** elenco dalla più recente, la selezionata è evidenziata. Eliminazione con cestino al passaggio del mouse o trascinando a sinistra, con "Annulla".
- **Messaggi:** utente a destra in verde, assistente in scheda chiara con Markdown (elenchi, grassetto, tabelle).
- **Attesa:** scheda con skeleton e passi dell'agente che si spuntano, indicatore "elaborazione in corso", invio disabilitato.
- **Nutri-Score:** striscia A-E con la lettera attiva ingrandita e la sigla sempre leggibile.
- **Allergeni:** quattro esiti, ognuno con icona e testo (Contiene, Tracce, Assente, Non verificabile). Il colore non è mai l'unico segnale. "Non verificabile" non è mai reso come "Assente".
- **Fonti:** chip numerati sotto la risposta, con documento, sezione e pagina.
- **Strumenti utilizzati:** pannello espandibile con strumento, argomenti, esito (ok, vuoto, errore) e durata.
- **Errore del modello:** messaggio nella conversazione con "Riprova"; l'interfaccia resta utilizzabile.

## Da concordare con l'agente

Per mostrare Nutri-Score e allergeni come componenti grafici la risposta dell'agente deve includere dati strutturati dei prodotti (`schede_prodotto`: codice a barre, nome, marca, Nutri-Score, valori per 100 g, esito allergeni). Proposta di modifica a `docs/contratti.md`, da approvare con Syria.

## Prossimi passi

1. Scheletro dell'app: back-end FastAPI, PostgreSQL, front-end server-rendered con HTMX e JavaScript solo per gesture e streaming.
2. Agente simulato per sviluppare e testare senza LM Studio.
3. Docker Compose con i servizi dell'applicazione.
4. Controllo visivo finale sull'app vera con `/ui-check`.
