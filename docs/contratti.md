# Contratti tra i componenti

Stato: **BOZZA**. Dal 1° dicembre 2026 il contratto dell'agente è quello di Syria, definito nel codice in `condivisi/contratti.py` (modelli Pydantic, un solo posto per nomi di campi ed eventi). Questo documento lo riassume e non lo sostituisce: in caso di differenza vale il codice. La parte sulla ricerca (sezione 1) è ancora da approvare con Jiawei. Ogni modifica richiede l'accordo di tutti e tre e un commit `docs(contratti): ...`.

Convenzioni: JSON, nomi dei campi in italiano senza accenti, codifica UTF-8.

## 1. Risultato dello strumento di ricerca (Jiawei -> Syria)

Strumento MCP `cerca_linee_guida(query, direttiva=None, k=4)`. L'interfaccia che l'agente si aspetta è la classe `RicercaLineeGuida` di Syria (`cerca(query, direttiva, k)` e `direttive()`), e il formato del passaggio è `Passaggio` in `condivisi/contratti.py`:

```json
{"testo": "...", "direttiva": 6, "titolo_direttiva": "Zuccheri, dolci e bevande zuccherate: meno è meglio",
 "sezione": "Dolci", "pagina": 84, "punteggio": 0.82}
```

- `direttiva` (numero 1..13) e `pagina` devono essere quelli veri del PDF CREA 2018: l'agente li mostra come citazione `[Direttiva N, p. X]` e controlla che ogni citazione corrisponda a un passaggio recuperato.
- Passaggi dal più al meno pertinente. Nessun risultato pertinente: elenco vuoto.
- **Da confermare con Jiawei:** questa proposta sostituisce la bozza precedente (con `id`, `fascia`, `modalita`).

## 2. API dell'agente (Syria -> Tomas)

L'agente è un servizio HTTP senza stato, non pubblicato fuori dalla rete Docker. Specifica completa: `docs/superpowers/specs/2026-11-30-agente-design.md` nel ramo `feature/agente`.

### `POST /chat` (risposta in streaming SSE)

```json
{
  "messaggi": [
    {"ruolo": "utente", "contenuto": "Sono allergico alle arachidi"},
    {"ruolo": "assistente", "contenuto": "..."},
    {"ruolo": "utente", "contenuto": "Posso mangiare i Frollini Dorati?"}
  ],
  "allergeni_utente": ["arachidi"],
  "prodotti_recenti": [{"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}]
}
```

- L'ultimo messaggio deve essere dell'utente. Nella cronologia va solo il testo. Richiesta non valida: HTTP 422 senza stream.
- `allergeni_utente` e `prodotti_recenti` sono campi persistenti: l'agente li restituisce aggiornati alla fine di ogni turno (anche in caso di errore), il back-end li salva e li rimanda. Gli allergeni sono nomi canonici (`frutta_a_guscio`, `arachidi`, ...) oppure `altro:<testo>`.
- Non esiste più `riassunto`: l'agente tiene solo gli ultimi messaggi della cronologia.

### Eventi

| Evento | Dati |
|---|---|
| `strumento_inizio` | `{id, nome, argomenti}` |
| `strumento_fine` | `{id, nome, esito: "ok"\|"errore", codice_errore, durata_ms}` |
| `token` | `{testo}`: pezzo della risposta; gli avvisi arrivano come ultimi `token`, in formato citazione Markdown |
| `fonti` | `{fonti: [{documento, direttiva, titolo_direttiva, sezione, pagina}]}`, sempre prima di `fine` |
| `fine` | `{testo_completo, allergeni_utente, prodotti_recenti, schede_prodotto, avvisi}` |
| `errore` | `{codice, messaggio, allergeni_utente, prodotti_recenti}`, ultimo evento di un turno fallito |

- `testo_completo` contiene già gli avvisi ed è il testo da salvare.
- Le citazioni nel testo hanno il formato `[Direttiva N, p. X]`. Le fonti non hanno `id`: il front-end ne ricava uno da direttiva e pagina (`d6-p84`).
- `schede_prodotto`: `{codice_a_barre, nome, marca, nutriscore ("a".."e" o null), valori_100g: {energia_kcal, grassi, zuccheri, sale, proteine}, allergeni: [{allergene, esito, campo, dettaglio}] | null}`. `esito` vale `presente`, `tracce`, `assente` o `non_verificabile`; un valore `null` vuol dire dato non disponibile; `allergeni` è `null` se non è stata fatta nessuna verifica.
- Codici di errore: `modello_non_raggiungibile`, `strumento_non_disponibile`, `limite_iterazioni`, `contesto_troppo_lungo`, `richiesta_non_valida`, `errore_interno`.

### `GET /salute`

```json
{"agente": "ok", "modello": "ok" | "non_raggiungibile", "mcp": "ok" | "non_raggiungibile"}
```

## 3. API del back-end (Tomas -> front-end)

Il front-end conosce solo questa API. La documentazione OpenAPI generata (`/docs`, `/openapi.json`) è il contratto effettivo.

| Metodo | Percorso | Funzione |
|---|---|---|
| `POST` | `/api/chat` | crea una conversazione vuota |
| `GET` | `/api/chat` | elenco dalla più recente: id, titolo, data ultimo messaggio |
| `GET` | `/api/chat/{id}` | conversazione con messaggi in ordine cronologico |
| `PATCH` | `/api/chat/{id}` | rinomina e/o fissa: corpo `{"titolo": "..."}` e/o `{"fissata": true}`; la risposta ha `fissata_il` e `posizione_fissata` (null se non fissata). Massimo 10 fissate: l'undicesima risponde `409`. Una nuova fissata va in cima |
| `PUT` | `/api/chat/fissate/ordine` | riordina le fissate: `{"ids": [...]}` con tutte e sole le fissate attive nell'ordine voluto (altrimenti `409`) |
| `PUT` | `/api/chat/{id}/allergeni` | sostituisce gli allergeni ricordati: `{"allergeni": ["glutine", "altro:kiwi"]}`; nomi in minuscolo, doppioni tolti, formato `nome_con_underscore` o `altro:testo` (altrimenti `422`); `404` se la chat non esiste. L'agente riceve la lista salvata a ogni turno, quindi la modifica dell'utente vale subito |
| `POST` | `/api/chat/cestino/ripristina` | ripristina più conversazioni: `{"ids": [...]}`, risposta `{"eseguite": n}`. Una fissata torna fissata solo se ci sono meno di 10 fissate |
| `POST` | `/api/chat/cestino/elimina` | elimina per sempre più conversazioni dal cestino: `{"ids": [...]}`, risposta `{"eseguite": n}` |
| `DELETE` | `/api/chat/{id}` | sposta la conversazione nel cestino (non si apre più, i messaggi restano) |
| `GET` | `/api/chat/cestino` | conversazioni nel cestino: id, titolo, `eliminata_il`, `scade_il` (30 giorni dopo) |
| `GET` | `/api/chat/cerca?q=...` | cerca nei titoli e nei messaggi (anche nel cestino), senza distinguere maiuscole né accenti; `q` da 2 a 100 caratteri. Risposta: massimo 30 conversazioni (attive prima, poi quelle nel cestino) con id, titolo, `aggiornata_il`, `eliminata_il` (null se attiva), `nel_titolo` e `corrispondenze` (fino a 3 messaggi: id, ruolo, contenuto) |
| `POST` | `/api/chat/{id}/ripristina` | riporta la conversazione dal cestino all'elenco |
| `DELETE` | `/api/chat/{id}/definitiva` | elimina per sempre una conversazione che è nel cestino |
| `POST` | `/api/chat/{id}/messaggi` | invia un messaggio, risposta in streaming SSE (stessi eventi dell'agente) |
| `GET` | `/api/stato` | stato di back-end, agente, modello |

Errori generati dal back-end stesso (stesso formato dell'evento `errore`, salvati come messaggio di errore): `agente_non_raggiungibile`, `agente_timeout`, `agente_errore`, `flusso_interrotto` (l'agente chiude senza `fine`), `interrotto` (il browser chiude la connessione).

`GET /api/chat/{id}` restituisce anche `allergeni_utente` (lista di stringhe, vuota se l'utente non ne ha dichiarati): l'interfaccia può mostrare gli allergeni ricordati. Il back-end li rimanda all'agente a ogni turno e li sostituisce con quelli restituiti nell'evento `fine`. Se `fine` non contiene il campo, o non è una lista di stringhe, i valori salvati restano com'erano; un errore dell'agente non li modifica.

`GET /api/chat/{id}` restituisce `allergeni_utente`; `prodotti_recenti` si salva e si rimanda all'agente ma non è esposto dall'API. Il back-end ricostruisce l'elenco degli strumenti dagli eventi `strumento_inizio` e `strumento_fine` e salva il testo da `fine.testo_completo`. Un evento `errore` aggiorna anche allergeni e prodotti recenti.

Il titolo della conversazione è l'inizio del primo messaggio (60 caratteri al massimo). Il back-end salva il messaggio dell'utente prima di chiamare l'agente e quello dell'assistente (con fonti e strumenti) a flusso concluso. Se l'agente fallisce, salva un messaggio di errore nella conversazione.

## 4. Schema del database delle conversazioni

- `conversazioni(id uuid, titolo text, riassunto text (non usato), allergeni_utente jsonb, prodotti_recenti jsonb, creata_il timestamptz, aggiornata_il timestamptz)`
- `messaggi(id uuid, conversazione_id uuid, ruolo text, contenuto text, fonti jsonb, strumenti jsonb, schede_prodotto jsonb, errore boolean, creato_il timestamptz)`

`allergeni_utente` e `prodotti_recenti` sono quelli restituiti dall'agente a ogni turno e rimandati nella richiesta successiva: liste JSON (default `[]`). La colonna `riassunto` resta nello schema ma non è più usata.

**Schemi condivisi (adottati il 1° dicembre 2026):** richiesta, risposta ed eventi SSE sono modelli Pydantic in `condivisi/`, usati dall'agente vero e dall'agente finto.

`ruolo` vale `utente` oppure `assistente`.
