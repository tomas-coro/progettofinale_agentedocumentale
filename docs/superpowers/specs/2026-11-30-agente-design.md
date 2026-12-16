# Specifica — Componente "Agente e strumenti" (Traccia C, spesa)

Data: 2026-11-30 · Branch di destinazione: `feature/agente` · Repo: `tomas-coro/progettofinale_agentedocumentale`

Le scelte marcate **[scelta del progettista]** non sono state discusse con l'autrice: sono default ragionevoli, da rivedere liberamente.

---

## 1. Scopo

Prototipo di assistente per la spesa (Traccia C del PDF `PF_ARTI_Assistente_agentico_con_recupero_doc.pdf`). Questo componente comprende: grafo dell'agente (LangGraph), istruzioni, server MCP con gli strumenti, client MCP, API HTTP con streaming SSE verso l'interfaccia del collega.

Scenari principali (quelli da mostrare in presentazione):
1. **Valori nutrizionali** di un prodotto («quanti zuccheri hanno i biscotti X?»).
2. **Allergeni**: «sono allergico alle arachidi, posso mangiare il prodotto X?».
3. **Confronto** di due prodotti, ad esempio sul Nutri-Score (fatto dal modello leggendo i risultati di `cerca_prodotto`, presentato in tabella).
4. Domande di educazione alimentare con citazione delle **linee guida CREA 2018** (requisito della traccia).

Il codice viene scritto dall'assistente e poi studiato dall'autrice, che dovrà saperlo spiegare riga per riga: **leggibilità e semplicità prevalgono sull'eleganza**. Commenti e nomi in italiano.

## 2. Obiettivi, non-obiettivi, anti-obiettivi

**Obiettivi**
- Requisiti comuni 1, 2, 3, 5, 6 del PDF per la parte agente, e controlli specifici 4.5 della Traccia C.
- Streaming parola per parola del testo della risposta (richiesto dal docente, anche se il PDF lo indica come facoltativo).
- Funzionamento autonomo rispetto agli altri componenti: catalogo prodotti e ricerca nelle linee guida **di prova**, sostituibili in seguito senza cambiare gli strumenti.

**Non-obiettivi (per ora)**
- `confronta_prodotti` (facoltativo, rimandato).
- Script di acquisizione da Open Food Facts (non è ancora deciso chi lo scrive).
- Script di prova degli scenari con il modello vero (rimandato).
- Rimozione di allergeni già dichiarati («non sono più allergico a…»): limite noto.
- Riassunto della cronologia con il modello.
- Interfaccia web, database delle conversazioni, `docker-compose.yml` (sono del collega "Applicazione").
- Database vettoriale e ingestion (sono del collega "Documenti e retrieval").

**Anti-obiettivi (fallimento anche se "funziona")**
- **Una risposta sbagliata sugli allergeni**, in particolare un «assente» o «puoi mangiarlo» non supportato dai dati. È il rischio principale: ogni scelta progettuale ambigua va risolta a favore della prudenza.
- Interfaccia bloccata quando il modello o il server MCP non rispondono.
- Valori nutrizionali, allergeni o fonti inventati dal modello.

## 3. Vincoli

- Python 3.12. LangGraph, FastAPI, SDK ufficiale `mcp` (FastMCP), `langchain-mcp-adapters`, `langchain-openai` (client compatibile OpenAI verso LM Studio).
- Modello: **Gemma 4 E4B** su LM Studio, endpoint compatibile OpenAI. Modello piccolo: descrizioni degli strumenti brevi, parametri semplici (stringhe, interi, liste di stringhe), niente oggetti annidati negli argomenti.
- La Context Length effettiva è quella impostata in LM Studio: va resa configurabile.
- Agente e server MCP girano in **container separati** e comunicano via Streamable HTTP; tutto deve partire con `docker compose up` (compose del collega).
- Agente **senza stato** tra le richieste HTTP: la cronologia arriva nella richiesta.
- Conventional commits con descrizione in italiano (es. `feat: aggiunto nodo router`).
- Consegna del progetto: 16 dicembre.

## 4. Architettura

```
interfaccia (collega) ──HTTP/SSE──► [servizio agente: FastAPI + LangGraph] ──Streamable HTTP──► [server MCP: FastMCP]
                                              │                                                     │
                                              └──OpenAI API──► LM Studio (sull'host)                ├─► catalogo prodotti (SQLite)
                                                                                                    └─► ricerca linee guida (di prova)
```

Due servizi, due Dockerfile: `agente` e `mcp`.

## 5. Il grafo

```
START → [taglio_cronologia] → [router] ─in_ambito──────────► [agente] ⇄ [strumenti]   (max N giri)
                                   └─fuori_ambito / medico─► [rifiuto] → END   │
                                                                               │ risposta finale
                                                                               ▼
                                                                         [finalizza] → END
            da qualsiasi nodo, in caso di errore tecnico → [errore] → END
```

Non esiste un nodo Revisore bloccante: con lo streaming il testo è già sullo schermo prima di poter essere controllato. I controlli sono codice in `finalizza` e possono solo **aggiungere avvisi**, non riscrivere né far ripetere la risposta (limite noto, da documentare).

### 5.1 Stato

```python
class StatoAgente(TypedDict):
    messaggi: Annotated[list[AnyMessage], add_messages]
    allergeni_utente: Annotated[list[str], unisci_allergeni]   # unione senza duplicati
    prodotti_recenti: list[dict]   # [{codice_a_barre, nome}], ultimi 5 prodotti visti, il più recente in fondo
    ambito: Literal["in_ambito", "fuori_ambito", "medico"]
    iterazioni: int
    fonti: list[dict]
    schede_prodotto: list[dict]
    avvisi: list[str]
    errore: str | None
```

- `unisci_allergeni(vecchi, nuovi)` = `vecchi + [a for a in nuovi if a not in vecchi]`. Un nodo restituisce solo gli allergeni **nuovi**; non è possibile perderne.
- Persistono tra i turni (arrivano nella richiesta, tornano nella risposta): `messaggi` (solo testo utente/assistente, vedi 7.1), `allergeni_utente` e `prodotti_recenti`.
- `prodotti_recenti` lo aggiorna `finalizza`: aggiunge in coda i prodotti delle schede del turno (senza duplicati, un prodotto già presente viene spostato in coda) e tiene solo gli ultimi `PRODOTTI_RECENTI_MAX` (default 5). Serve alla rete di sicurezza sugli allergeni per i prodotti di turni precedenti (decisione dell'autrice). Tutto il resto vale solo per il turno; `iterazioni` parte da 0 a ogni richiesta.
- Gli allergeni sono memorizzati con **nomi canonici** (vedi 6.4), non con le parole dell'utente.

### 5.2 Nodi

**`taglio_cronologia`** (senza modello)
- Mantiene gli ultimi `CRONOLOGIA_MAX_MESSAGGI` messaggi precedenti al turno (default 6 = 3 scambi) più il messaggio corrente.
- Stima i token (caratteri / 4) di: istruzioni di sistema + schemi degli strumenti + messaggi. Se supera `CONTESTO_BUDGET_TOKEN` toglie i messaggi più vecchi uno alla volta.
- Se anche il solo messaggio corrente non entra → `errore = "contesto_troppo_lungo"`.

**`router`** (modello, output strutturato JSON schema)
- Input: ultimo messaggio utente + i due messaggi precedenti (per capire risposte brevi tipo «sì, quello»).
- Output: `{"ambito": "in_ambito"|"fuori_ambito"|"medico", "allergeni_nuovi": [<nomi canonici>], "allergeni_altri": [<testo libero>]}`. L'elenco dei nomi canonici ammessi è un `enum` nello schema; ciò che non rientra va in `allergeni_altri` (vedi 6.4).
- `medico` = richieste di diagnosi, diete per patologie, terapie. Una semplice allergia dichiarata **non** è `medico`.
- Nel dubbio → `in_ambito`. Se l'output non è valido (JSON malformato) → `in_ambito` e nessun allergene, senza errore.
- Modello non raggiungibile → `errore = "modello_non_raggiungibile"`.

**`rifiuto`** (senza modello)
- Testo fisso a seconda di `ambito`; viene inviato come eventi `token` (così l'interfaccia lo tratta come una risposta normale).
  - fuori ambito: spiega che l'assistente tratta solo prodotti alimentari confezionati e sana alimentazione.
  - medico: non fornisce indicazioni mediche, diete per patologie o diagnosi; rinvia al medico.

**`agente`** (modello con strumenti collegati, in streaming)
- Prompt di sistema (in `istruzioni.py`) con le regole della traccia: usare gli strumenti invece della memoria; citare le linee guida nel formato `[Direttiva N, p. X]`; dichiarare l'assenza di evidenze; non dire mai che un allergene è assente senza il risultato di `verifica_allergeni`; con allergeni dichiarati, chiamare sempre `verifica_allergeni` sui prodotti di cui si parla; chiedere chiarimenti se `cerca_prodotto` restituisce `corrispondenze_eccessive`; confronti tra prodotti in tabella Markdown; niente indicazioni mediche.
- Gli allergeni dichiarati vengono inseriti nel prompt di sistema a ogni giro («Allergeni dichiarati dall'utente: arachidi, latte»).
- Incrementa `iterazioni`.

**`strumenti`** (senza modello) — nodo scritto a mano, non il `ToolNode` predefinito, per emettere gli eventi e distinguere gli errori.
- Per ogni `tool_call` dell'ultimo messaggio: emette `strumento_inizio`, chiama lo strumento sul server MCP, emette `strumento_fine` (con esito e durata), aggiunge un `ToolMessage` con il JSON del risultato.
- Argomenti non validi (errore di validazione) → il messaggio d'errore torna al modello come `ToolMessage`, così può correggersi; il giro conta nelle iterazioni.
- Server MCP non raggiungibile / eccezione → `errore = "strumento_non_disponibile"`.

**`finalizza`** (senza modello) — opera sui risultati degli strumenti del turno corrente.
1. **Fonti**: dai passaggi restituiti da `cerca_linee_guida`. Estrae le citazioni dal testo (regex sul formato `[Direttiva N, p. X]`): le fonti mostrate sono i passaggi citati; se il testo non contiene citazioni riconoscibili ma la ricerca è stata usata, mostra tutti i passaggi recuperati. Una citazione che non corrisponde a nessun passaggio recuperato → avviso «una citazione non è stata trovata tra le fonti recuperate».
2. **Schede prodotto**: dai prodotti restituiti da `cerca_prodotto` con esito `ok` (uno per codice a barre). A ciascuna scheda si unisce l'esito di `verifica_allergeni` se già calcolato nel turno.
3. **Rete di sicurezza allergeni**: se `allergeni_utente` non è vuoto e una scheda non ha l'esito allergeni, `finalizza` chiama **direttamente** lo strumento `verifica_allergeni` via MCP (senza passare dal modello; l'agente non ha accesso al database) e aggiunge l'esito alla scheda. Se questa chiamata fallisce, la scheda riporta tutti gli allergeni come `non_verificabile`.
   **Prodotti di turni precedenti**: se `allergeni_utente` non è vuoto e il testo della risposta nomina un prodotto di `prodotti_recenti` (confronto case-insensitive sul nome) che non ha una scheda in questo turno, `finalizza` chiama `cerca_prodotto` per codice a barre e `verifica_allergeni` via MCP, crea la scheda con l'esito e aggiunge l'avviso «verifica allergeni eseguita automaticamente su <nome>: controlla l'esito nella scheda». Il confronto per nome è volutamente semplice **[scelta del progettista]**. Se il modello ha discusso allergeni di un prodotto senza aver chiamato `verifica_allergeni` → avviso «verifica allergeni eseguita automaticamente: controlla l'esito nella scheda del prodotto».
4. **Avviso etichetta**: se nel turno è stato usato uno strumento sui prodotti, aggiunge sempre «I dati provengono da Open Food Facts, inseriti da volontari: verifica sempre l'etichetta del prodotto».
5. Gli avvisi vengono inviati come eventi `token` in coda al testo (separati da una riga vuota, in formato citazione Markdown `> ⚠ …`), in modo che il testo salvato dall'interfaccia sia completo.

**`errore`** (senza modello) — termina il turno; lo strato HTTP invia l'evento `errore`. Se prima dell'errore era già stato inviato del testo e `allergeni_utente` non è vuoto, il messaggio d'errore aggiunge: «La risposta è incompleta: le informazioni sugli allergeni non sono state verificate» **[scelta del progettista]**.

### 5.3 Archi

| Da | Condizione | A |
|---|---|---|
| START | sempre | `taglio_cronologia` |
| `taglio_cronologia` | `errore` impostato | `errore` |
| `taglio_cronologia` | altrimenti | `router` |
| `router` | `errore` impostato | `errore` |
| `router` | `in_ambito` | `agente` |
| `router` | `fuori_ambito` / `medico` | `rifiuto` |
| `agente` | `errore` impostato | `errore` |
| `agente` | `tool_calls` e `iterazioni < MAX_ITERAZIONI` | `strumenti` |
| `agente` | `tool_calls` e `iterazioni ≥ MAX_ITERAZIONI` | `errore` (`limite_iterazioni`) |
| `agente` | nessuna `tool_calls` | `finalizza` |
| `strumenti` | `errore` impostato | `errore` |
| `strumenti` | altrimenti | `agente` |
| `rifiuto`, `finalizza`, `errore` | sempre | END |

`MAX_ITERAZIONI` default 6. Ogni chiamata al modello ha timeout `LLM_TIMEOUT_S` (default 120 s): scaduto → `modello_non_raggiungibile`.

## 6. Server MCP e strumenti

FastMCP, trasporto Streamable HTTP su `0.0.0.0:8000`, percorso `/mcp`. Ogni strumento ha docstring breve (quando usarlo e quando no), parametri tipizzati e risultato come modello Pydantic.

### 6.1 Convenzione dei risultati (uguale per tutti gli strumenti)

```json
{"esito": "ok", ...dati...}
{"esito": "errore", "codice": "<codice>", "messaggio": "<testo per il modello>", ...eventuali dati utili...}
```

Gli errori **di dominio** sono risultati normali con `esito: "errore"`. Solo i guasti tecnici sono eccezioni.

### 6.2 `cerca_prodotto`

- Parametri: `nome: str | None`, `codice_a_barre: str | None`, `categoria: str | None`.
- Ricerca: codice a barre esatto; oppure nome, case-insensitive, come sottostringa di `nome` o `marca`; filtro opzionale per categoria.
- Risultato ok: `prodotti: [{codice_a_barre, nome, marca, categoria, nutriscore, valori_100g: {energia_kcal, grassi, zuccheri, sale, proteine}}]` (valori mancanti = `null`, mai inventati).
- Errori: `parametri_non_validi` (né nome né codice), `nessun_prodotto`, `corrispondenze_eccessive` (più di 5 risultati; include `suggerimenti`: i primi 5 nomi con marca).

### 6.3 `verifica_allergeni` — deterministico

- Parametri: `codice_a_barre: str`, `allergeni: list[str]` (nomi canonici o sinonimi italiani).
- Risultato ok: `prodotto: {codice_a_barre, nome, marca}`, `esiti: [{allergene, esito, campo, dettaglio}]`, con `esito ∈ {presente, tracce, assente, non_verificabile}` e `campo` = campo del prodotto da cui deriva (`allergens_tags`, `traces_tags`, oppure `null`).
- Logica, per ogni allergene, in quest'ordine:
  1. allergene non riconosciuto dal dizionario → `non_verificabile` (dettaglio: «allergene non gestito»);
  2. tag in `allergens_tags` → `presente`;
  3. tag in `traces_tags` → `tracce`;
  4. prodotto senza dati ingredienti (`ingredienti` vuoto o assente) → `non_verificabile`;
  5. altrimenti → `assente`.
- Errori: `prodotto_inesistente`; `dati_allergeni_mancanti` quando il prodotto non ha dati ingredienti (in questo caso il risultato include comunque `esiti`, tutti `non_verificabile`).
- La logica vive in una funzione pura `verifica(prodotto, allergeni) -> list[EsitoAllergene]` in `server_mcp/allergeni.py`, testabile senza database.

### 6.4 Dizionario allergeni

I 14 allergeni UE con nome canonico, tag Open Food Facts e sinonimi italiani, ad esempio:

| Canonico | Tag OFF | Sinonimi |
|---|---|---|
| `frutta_a_guscio` | `en:nuts` | frutta a guscio, noci, nocciole, mandorle, pistacchi, anacardi |
| `arachidi` | `en:peanuts` | arachidi, noccioline |
| `latte` | `en:milk` | latte, lattosio, latticini |
| `glutine` | `en:gluten` | glutine, frumento, grano, orzo, segale, avena |
| `uova` | `en:eggs` | uova, uovo |
| `soia` | `en:soybeans` | soia |
| … | … | pesce, crostacei, molluschi, sedano, senape, sesamo, lupini, solfiti |

Normalizzazione: minuscolo, senza spazi superflui. Nota: «lattosio» è un'intolleranza ma viene mappato su `latte` per prudenza.

**Allergeni fuori dai 14** (es. kiwi, pomodoro) **[scelta del progettista]**: non vengono mai scartati. Il router li restituisce in un secondo campo `allergeni_altri` (testo libero, minuscolo) e vengono salvati in `allergeni_utente` con prefisso `altro:` (es. `altro:kiwi`). Entrano nel prompt e nella rete di sicurezza come gli altri; `verifica_allergeni` restituisce per loro sempre `non_verificabile` («allergene non gestito: controlla l'elenco ingredienti in etichetta»).

### 6.5 `cerca_linee_guida` — versione di prova

- Parametri: `query: str`, `direttiva: int | None`, `k: int = 4` (massimo 8).
- Risultato ok: `passaggi: [{testo, direttiva, titolo_direttiva, sezione, pagina, punteggio}]`. **Questo formato è la proposta di contratto per il collega del retrieval.**
- Implementazione di prova: un file JSON con circa 10–15 passaggi scritti a mano su temi tipici (dolci, frutta e verdura, sale, zuccheri, bevande), marcati chiaramente come dati di prova (campo `testo` che inizia con `[PROVA]`), punteggio per sovrapposizione di parole.
- Errori: `nessun_risultato_pertinente` (nessun passaggio sopra la soglia di punteggio), `direttiva_inesistente`.
- Il testo di ogni passaggio viene troncato a `PASSAGGIO_MAX_CARATTERI` (default 800) per contenere il contesto.
- Sostituzione futura: il wrapper chiama una funzione `cerca(query, direttiva, k) -> list[Passaggio]` fornita dal collega; solo questo file cambia.

### 6.6 Catalogo di prova

- SQLite generato all'avvio del server MCP da un file JSON di prova (`dati/catalogo_prova.json`), se il `.db` non esiste.
- Schema tabella `prodotti`: `codice_a_barre` (PK), `nome`, `marca`, `categoria`, `nutriscore`, `energia_kcal`, `grassi`, `zuccheri`, `sale`, `proteine`, `ingredienti`, `allergens_tags` (JSON), `traces_tags` (JSON). Lo script vero di Open Food Facts dovrà produrre lo stesso schema.
- Circa 12 prodotti **con nomi e marche inventati** (non prodotti reali, per non attribuire dati falsi a marche esistenti), codici a barre fittizi, 3–4 categorie (biscotti, cereali, yogurt, bevande). Casi da includere apposta:
  - un prodotto con arachidi in `allergens_tags`;
  - uno con frutta a guscio solo in `traces_tags`;
  - uno senza ingredienti (→ `non_verificabile`);
  - più di 5 prodotti che contengono la stessa parola (→ `corrispondenze_eccessive`);
  - due biscotti con Nutri-Score diversi (per lo scenario di confronto);
  - un prodotto con un valore nutrizionale mancante.

## 7. API HTTP (servizio agente)

**Dipendenza aperta**: il collega "Applicazione" ha scritto una bozza in `docs/contratti.md` (ramo `feature/app`, non ancora leggibile su GitHub). Questa sezione riflette quanto concordato a voce; i nomi dei campi vanno allineati a quel documento quando sarà disponibile. Il piano procede con i nomi di questa specifica, considerati **provvisori**: tutti i nomi di campi ed eventi stanno solo in `condivisi/contratti.py`, così l'allineamento tocca un solo file. Gli schemi stanno in un modulo Pydantic condiviso (vedi 8), così l'agente finto del collega e quello vero usano gli stessi tipi.

### 7.1 `POST /chat` → `text/event-stream`

Richiesta:
```json
{
  "messaggi": [{"ruolo": "utente"|"assistente", "contenuto": "..."}],
  "allergeni_utente": ["arachidi"],
  "prodotti_recenti": [{"codice_a_barre": "...", "nome": "..."}]
}
```
L'ultimo messaggio è quello corrente, con `ruolo: "utente"`. La cronologia contiene solo testo utente/assistente; le chiamate agli strumenti dei turni passati non vengono salvate né rimandate **[scelta del progettista]**.

Eventi SSE (`event:` + `data:` JSON):

| Evento | Dati |
|---|---|
| `strumento_inizio` | `{id, nome, argomenti}` |
| `strumento_fine` | `{id, nome, esito: "ok"\|"errore", codice_errore?, durata_ms}` |
| `token` | `{testo}` — solo testo del nodo `agente`, del nodo `rifiuto` e degli avvisi di `finalizza`; mai i token del `router` né le chiamate agli strumenti |
| `fonti` | `{fonti: [{documento, direttiva, titolo_direttiva, sezione, pagina}]}` — inviato prima di `fine`, anche se vuoto |
| `fine` | `{testo_completo, allergeni_utente, prodotti_recenti, schede_prodotto, avvisi}` |
| `errore` | `{codice, messaggio, allergeni_utente, prodotti_recenti}` — ultimo evento dello stream. Contiene i campi persistenti così un allergene dichiarato in un turno finito in errore non va perso **[scelta del progettista]** |

`schede_prodotto`: `[{codice_a_barre, nome, marca, nutriscore, valori_100g, allergeni: [{allergene, esito, campo}] | null}]`.

Codici di errore: `modello_non_raggiungibile`, `strumento_non_disponibile`, `limite_iterazioni`, `contesto_troppo_lungo`, `richiesta_non_valida`, `errore_interno`. Messaggi in italiano, pensati per l'utente finale. Richiesta malformata → HTTP 422 normale di FastAPI (non stream).

Streaming: `grafo.astream(..., stream_mode=["messages", "custom"])`. I token arrivano dalla modalità `messages`, filtrati per `langgraph_node == "agente"` e solo per contenuto testuale; gli eventi degli strumenti e gli avvisi da `get_stream_writer()` (modalità `custom`).

### 7.2 `GET /salute`

`{"agente": "ok", "modello": "ok"|"non_raggiungibile", "mcp": "ok"|"non_raggiungibile"}` — controlla `GET {LMSTUDIO_BASE_URL}/models` e la lista degli strumenti MCP, con timeout breve.

## 8. Struttura dei file **[scelta del progettista, da allineare con la struttura del repo del collega]**

```
agente/
├── Dockerfile
├── pyproject.toml
├── agente/
│   ├── config.py          # variabili d'ambiente
│   ├── stato.py           # StatoAgente, unisci_allergeni
│   ├── istruzioni.py      # prompt di agente, router; testi fissi di rifiuto e avvisi
│   ├── modello.py         # ChatOpenAI verso LM Studio
│   ├── client_mcp.py      # MultiServerMCPClient, caricamento strumenti
│   ├── nodi/              # un file per nodo
│   ├── archi.py           # funzioni degli archi condizionali
│   ├── grafo.py           # costruisci_grafo()
│   └── api.py             # FastAPI: /chat (SSE), /salute
└── tests/
server_mcp/
├── Dockerfile
├── pyproject.toml
├── server_mcp/
│   ├── server.py          # FastMCP, registrazione strumenti
│   ├── modelli.py         # Pydantic dei risultati
│   ├── catalogo.py        # SQLite + caricamento del JSON di prova
│   ├── allergeni.py       # dizionario + funzione pura verifica()
│   ├── linee_guida.py     # ricerca di prova
│   └── strumenti.py
├── dati/                  # catalogo_prova.json, linee_guida_prova.json
└── tests/
condivisi/
└── contratti.py           # Pydantic: richiesta /chat, eventi SSE, Passaggio, SchedaProdotto, EsitoAllergene
```

`condivisi` è un piccolo pacchetto installabile da entrambi i servizi (e dall'agente finto del collega) **[scelta del progettista]**.

## 9. Configurazione (`.env.example`)

```
LMSTUDIO_BASE_URL=http://host.docker.internal:1234/v1
MODELLO=gemma-4-e4b            # nome come esposto da LM Studio
LLM_TIMEOUT_S=120
MCP_URL=http://mcp:8000/mcp
MAX_ITERAZIONI=6
CRONOLOGIA_MAX_MESSAGGI=6
CONTESTO_BUDGET_TOKEN=6000     # da adattare alla Context Length impostata in LM Studio
PASSAGGIO_MAX_CARATTERI=800
PRODOTTI_RECENTI_MAX=5
```

Nel compose, il servizio `agente` necessita di `extra_hosts: ["host.docker.internal:host-gateway"]` per raggiungere LM Studio sull'host (da segnalare al collega).

## 10. Test

- `pytest`. Nessun test usa LM Studio o la rete.
- Server MCP: test unitari di `cerca_prodotto`, `verifica_allergeni` (tutti i rami della logica in 6.3, inclusi sinonimi e allergene sconosciuto), `cerca_linee_guida`, sul catalogo di prova.
- Grafo: modello finto (sequenze predefinite di risposte e `tool_calls`) per verificare percorsi e archi: fuori ambito, medico, limite iterazioni, errore strumento, rete di sicurezza allergeni (anche su un prodotto di un turno precedente), allergene fuori dai 14, `allergeni_utente` presente nell'evento `errore`, avviso etichetta, citazione non trovata, contesto troppo lungo.
- API: `TestClient` su `/chat`, controllo della sequenza di eventi SSE e dell'evento `errore` con modello irraggiungibile.

## 11. Limiti noti (da riportare nel rapporto)

- Gli avvisi non possono correggere un testo già inviato in streaming.
- Gli allergeni dichiarati possono essere solo aggiunti, non rimossi.
- Dopo il taglio della cronologia i riferimenti a messaggi molto vecchi si perdono.
- Catalogo e linee guida sono dati di prova finché gli altri componenti non sono pronti.
- Gemma 4 E4B può scegliere male gli strumenti; mitigato da prompt e descrizioni, non eliminato.

## 12. Lasciato al costruttore

- Testi esatti dei prompt e delle docstring degli strumenti (nel rispetto delle regole in 5.2).
- Contenuto del catalogo e dei passaggi di prova (nel rispetto dei casi in 6.5 e 6.6).
- Gestione delle dipendenze (`pip`/`uv`), versioni precise delle librerie, dettagli dei Dockerfile.
