# Contratti tra i componenti

Stato: **BOZZA** proposta da Tomas, da approvare con Syria e Jiawei. Dopo l'approvazione ogni modifica richiede l'accordo di tutti e tre e un commit `docs(contratti): ...`.

Convenzioni: JSON, nomi dei campi in italiano senza accenti, date in ISO 8601 con fuso, codifica UTF-8.

## 1. Risultato dello strumento di ricerca (Jiawei -> Syria)

Strumento MCP `cerca_linee_guida(query, direttiva=None, k=5)`.

```json
{
  "modalita": "base",
  "query_usate": ["frequenza consumo dolci"],
  "passaggi": [
    {
      "id": "lg-03.2",
      "documento": "Linee guida per una sana alimentazione, rev. 2018",
      "direttiva": "Dolci",
      "sezione": "Quanto zucchero",
      "pagina": 41,
      "score": 0.78,
      "fascia": "affidabile",
      "testo": "..."
    }
  ],
  "nota": null
}
```

- `id`: breve, stabile, citabile nella risposta come `[lg-03.2]`.
- `fascia`: `affidabile`, `media` oppure `escluso` (i passaggi esclusi non vengono restituiti).
- `k`: massimo imposto dal codice. Se ridotto, lo spiega `nota`.
- Nessun risultato: `passaggi` vuoto e `nota` valorizzata. Mai un errore.
- Errori (query vuota, direttiva inesistente, servizio non raggiungibile): errore dello strumento con messaggio leggibile, senza traceback.

## 2. API dell'agente (Syria -> Tomas)

L'agente è un servizio HTTP senza stato: cronologia e riassunto arrivano dal chiamante e tornano aggiornati. Non è pubblicato fuori dalla rete Docker.

### `POST /chat`

Richiesta:

```json
{
  "messaggio": "Sono allergico alla frutta a guscio, quale biscotto posso comprare?",
  "cronologia": [
    {"ruolo": "utente", "contenuto": "..."},
    {"ruolo": "assistente", "contenuto": "..."}
  ],
  "riassunto": null
}
```

Risposta `200`:

```json
{
  "risposta": "testo in Markdown con citazioni [lg-03.2]",
  "fonti": [
    {"id": "lg-03.2", "documento": "Linee guida CREA 2018", "direttiva": "Dolci", "sezione": "Quanto zucchero", "pagina": 41, "url": null}
  ],
  "strumenti_usati": [
    {"nome": "verifica_allergeni", "argomenti": {"codice_a_barre": "800...", "allergeni": ["frutta a guscio"]}, "esito": "ok", "durata_ms": 412}
  ],
  "schede_prodotto": [
    {
      "codice_a_barre": "8000000000000",
      "nome": "Biscotti integrali",
      "marca": "Esempio",
      "nutriscore": "B",
      "per_100g": {"energia_kcal": 430, "grassi": 15.0, "zuccheri": 18.0, "sale": 0.6},
      "allergeni": [{"nome": "frutta a guscio", "esito": "assente"}]
    }
  ],
  "riassunto": null
}
```

- `esito` di uno strumento: `ok`, `vuoto` oppure `errore` (con campo `messaggio`).
- `fonti` contiene solo fonti realmente presenti nei risultati di ricerca del turno.
- `schede_prodotto` (proposta di Tomas, da approvare con Syria): prodotti citati nella risposta, con dati strutturati per mostrare Nutri-Score e allergeni come componenti grafici. Lista vuota se la risposta non cita prodotti. `nutriscore` vale `A`-`E` oppure `null`. `esito` di un allergene vale `contiene`, `tracce`, `assente` oppure `non_verificabile`: senza dati si usa sempre `non_verificabile`, mai `assente`.

### `POST /chat/stream`

Stessa richiesta, risposta `text/event-stream` (Server-Sent Events). Ogni evento ha `event:` e `data:` JSON.

| Evento | Dati | Quando |
|---|---|---|
| `strumento_inizio` | `{"nome": "...", "argomenti": {...}}` | l'agente avvia uno strumento |
| `strumento_fine` | `{"nome": "...", "esito": "ok", "durata_ms": 412}` | lo strumento ha finito |
| `token` | `{"testo": "..."}` | frammento di risposta |
| `fonti` | lista come in `/chat` | prima di `fine` |
| `schede_prodotto` | lista come in `/chat` | prima di `fine`, solo se non vuota |
| `fine` | `{"strumenti_usati": [...], "riassunto": null}` | risposta completa |
| `errore` | `{"codice": "modello_non_raggiungibile", "messaggio": "..."}` | qualsiasi errore, ultimo evento |

Con il revisore attivo, nello stream arriva solo la risposta approvata (da confermare con Syria).

### `GET /stato`

```json
{"agente": "ok", "modello": "ok", "mcp": "ok", "ricerca": "ok"}
```

Ogni voce vale `ok` o `non_disponibile`.

### Codici di errore

| Codice | Significato |
|---|---|
| `modello_non_raggiungibile` | LM Studio spento o URL errato |
| `strumento_non_disponibile` | server MCP non raggiungibile |
| `limite_iterazioni` | raggiunto `AGENTE_MAX_ITERAZIONI` |
| `richiesta_non_valida` | corpo della richiesta errato |

## 3. API del back-end (Tomas -> front-end)

Il front-end conosce solo questa API. La documentazione OpenAPI generata (`/docs`, `/openapi.json`) è il contratto effettivo.

| Metodo | Percorso | Funzione |
|---|---|---|
| `POST` | `/api/chat` | crea una conversazione vuota |
| `GET` | `/api/chat` | elenco dalla più recente: id, titolo, data ultimo messaggio |
| `GET` | `/api/chat/{id}` | conversazione con messaggi in ordine cronologico |
| `PATCH` | `/api/chat/{id}` | rinomina |
| `DELETE` | `/api/chat/{id}` | elimina conversazione e messaggi |
| `POST` | `/api/chat/{id}/messaggi` | invia un messaggio, risposta in streaming SSE (stessi eventi dell'agente) |
| `GET` | `/api/stato` | stato di back-end, agente, modello |

Errori generati dal back-end stesso (stesso formato dell'evento `errore`, salvati come messaggio di errore): `agente_non_raggiungibile`, `agente_timeout`, `agente_errore`, `flusso_interrotto` (l'agente chiude senza `fine`), `interrotto` (il browser chiude la connessione).

Il titolo della conversazione è l'inizio del primo messaggio (60 caratteri al massimo). Il back-end salva il messaggio dell'utente prima di chiamare l'agente e quello dell'assistente (con fonti e strumenti) a flusso concluso. Se l'agente fallisce, salva un messaggio di errore nella conversazione.

## 4. Schema del database delle conversazioni

- `conversazioni(id uuid, titolo text, riassunto text, creata_il timestamptz, aggiornata_il timestamptz)`
- `messaggi(id uuid, conversazione_id uuid, ruolo text, contenuto text, fonti jsonb, strumenti jsonb, schede_prodotto jsonb, errore boolean, creato_il timestamptz)`

`riassunto` è quello restituito dall'agente a ogni turno e rimandato nella richiesta successiva.

`ruolo` vale `utente` oppure `assistente`.
