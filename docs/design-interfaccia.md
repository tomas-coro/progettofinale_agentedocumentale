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

- **Conversazioni:** elenco dalla più recente, la selezionata è evidenziata. Ogni riga ha un menu "..." (su mobile sempre visibile) con Fissa/Rimuovi dai fissati (P), Rinomina (R, direttamente nella lista) ed Elimina (Canc). Le fissate (massimo 10, contatore "Fissate 3/10") stanno in cima e si riordinano con "Sposta su/giù" nel menu o, su desktop, trascinando la maniglia. Il Cestino ha righe compatte (due righe, azioni a icona), "Seleziona" per ripristinare o eliminare più chat, "Ripristina tutte" e "Svuota" con conferma. Niente scorrimento sulla riga: confliggeva con il gesto che chiude il cassetto. L'eliminazione: la conversazione va nel Cestino (voce in fondo alla sidebar) per 30 giorni, con avviso "Annulla" per 8 secondi, che si toglie trascinandolo in basso o di lato, con la X o con Esc. Dal Cestino si ripristina o si elimina per sempre (con conferma). Dopo 30 giorni il back-end la cancella da solo.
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
