# Documenti e retrieval (Jiawei)

Recupero documentale sulle *Linee guida per una sana alimentazione – Revisione 2018* (CREA): acquisizione e pulizia
del PDF, chunking con metadati, embedding, indice vettoriale Chroma e la classe `LineeGuidaCREA`, che sostituisce
`LineeGuidaProva` nel server MCP mantenendo la stessa interfaccia e il contratto `Passaggio` di `condivisi/contratti.py`.

## Integrazione nel server MCP

`LineeGuidaCREA` ha gli stessi metodi di `server_mcp.linee_guida.LineeGuidaProva`:

| Metodo | Restituisce |
|---|---|
| `cerca(query, direttiva=None, k=4)` | elenco di passaggi `{testo, direttiva, titolo_direttiva, sezione, pagina, punteggio}` dal più al meno pertinente (al massimo 8); **elenco vuoto** se nulla è pertinente |
| `direttive()` | `{0, 1, …, 13}` (0 = Introduzione) |

Se l'indice non è raggiungibile `cerca` solleva un'eccezione, che `_al_sicuro` del server trasforma in `errore_interno`.
Verificato con `server_mcp.strumenti.cerca_linee_guida` del ramo `feature/agente`: passaggi validi per `RisultatoPassaggi`
ed errori `direttiva_inesistente`, `nessun_risultato_pertinente`, `parametri_non_validi` corretti.

Aggancio nel server MCP (ramo `feature/integrazione-retrieval`, basato su `feature/agente`):

1. `server_mcp/server_mcp/server.py`: `main()` usa `LineeGuidaCREA(max_caratteri)` al posto di `LineeGuidaProva`
   (che resta per i test del server).
2. `server_mcp/pyproject.toml`: dipendenza dal pacchetto locale `retrieval`.
3. `server_mcp/Dockerfile`: installa `retrieval`, scarica il modello di embedding in fase di build
   (`RAG_EMBEDDING_CACHE=/modelli`), mette l'indice in `/dati/chroma` accanto a `catalogo.db` e al primo avvio
   esegue `python -m retrieval.ingest --se-vuota` prima del server. Ha un `HEALTHCHECK` con `start_period` di 1800 s.

Da fare nel `docker-compose.yml` (ramo `feature/app`) quando si sostituisce `agente-finto` con l'agente vero:
il servizio `mcp` deve avere un **volume su `/dati`** (altrimenti l'indice si rifà a ogni avvio) e l'agente deve
dipendere da `mcp` con `condition: service_healthy`, perché il primo avvio dura circa 14 minuti. Gli avvii successivi
sono immediati. L'immagine del server MCP cresce di circa 4 GB (modello di embedding e dipendenze).

```yaml
  mcp:
    build:
      context: .
      dockerfile: server_mcp/Dockerfile
    volumes:
      - dati_mcp:/dati
  agente:
    depends_on:
      mcp:
        condition: service_healthy
```

**Lunghezza dei passaggi**: i chunk sono lunghi fino a 1200 caratteri, mentre `PASSAGGIO_MAX_CARATTERI` del server
vale 800 (scelta di Syria per stare nel budget di contesto del modello locale), quindi i passaggi più lunghi vengono
troncati. Con `PASSAGGIO_MAX_CARATTERI=1200` arrivano interi, al costo di circa 400 token in più con k=4.

## Corpus

| | |
|---|---|
| Documento | *Linee guida per una sana alimentazione – Revisione 2018*, CREA Centro di ricerca Alimenti e Nutrizione (novembre 2019, ISBN 9788833850375) |
| File | `dati/linee_guida_crea_2018.pdf` (231 pagine PDF) |
| Parti indicizzate | Introduzione (p. 15) e direttive 1–13 (pp. 21–230). Escluse copertina, crediti, Presentazione e Preface (in inglese) |
| Numeri di pagina | quelli **stampati** sul documento (= pagina PDF − 1): corrispondono alle citazioni `[Direttiva N, p. X]` |

| N. | Direttiva | Pag. |
|---|---|---|
| 0 | Introduzione | 15 |
| 1 | Controlla il peso e mantieniti sempre attivo | 21 |
| 2 | Più frutta e verdura | 39 |
| 3 | Più cereali integrali e legumi | 51 |
| 4 | Bevi ogni giorno acqua in abbondanza | 61 |
| 5 | Grassi: scegli quali e limita la quantità | 75 |
| 6 | Zuccheri, dolci e bevande zuccherate: meno è meglio | 91 |
| 7 | Il sale? Meno è meglio | 101 |
| 8 | Bevande alcoliche: il meno possibile | 111 |
| 9 | Varia la tua alimentazione: come e perché | 125 |
| 10 | Consigli speciali per… (donna, crescita, anziani, sportivi) | 145 |
| 11 | Attenti alle diete e all'uso degli integratori senza basi scientifiche | 183 |
| 12 | La sicurezza degli alimenti dipende anche da te | 203 |
| 13 | Sostenibilità delle diete: tutti possiamo contribuire | 223 |

## Pipeline di ingestion

```
PDF ──► parsing.py ──► chunking.py ──► store.py (embedding) ──► Chroma
        paragrafi       chunk con        multilingual-e5-large   collezione
        + metadati      metadati         (ONNX, CPU)             linee_guida_crea_2018
```

1. **Parsing e pulizia** (`parsing.py`, PyMuPDF). Il PDF non ha segnalibri, quindi la struttura si ricava dal font:
   - titolo di direttiva: Calibri-Bold ~13.9 pt, forma `N. TITOLO`;
   - titolo di sezione: Calibri-Bold 11 pt, numerato (`1. Il peso e il bilancio energetico`), in maiuscolo
     (`COME COMPORTARSI`, `FALSE CREDENZE SUL PESO`) o breve titolo seguito da un paragrafo;
   - titoli consecutivi senza testo in mezzo si combinano, es. `Allattamento – Come comportarsi`
     (nella direttiva 10 "Come comportarsi" si ripete per ogni fascia di popolazione).

   Pulizia: ricomposizione delle parole giustificate spezzate in più frammenti, unione delle parole sillabate a fine
   riga, correzione delle cifre mal codificate dal font (`ϰ.` → `4.`), simboli Wingdings dei punti elenco → `•`,
   eliminazione di numeri di pagina, etichette dei grafici (< 8 pt) e frammenti solo numerici.
2. **Chunking** (`chunking.py`): il testo di ogni sezione è diviso in frasi e ricomposto in chunk di al massimo
   1200 caratteri con 200 di sovrapposizione. Un chunk **non attraversa mai due sezioni**, quindi la sezione
   citata è sempre quella giusta.
3. **Embedding** (`store.py`): `intfloat/multilingual-e5-large` con fastembed (ONNX, niente PyTorch), con i prefissi
   `passage:` / `query:` dei modelli e5. Il testo vettorizzato è preceduto da "Direttiva N: titolo. Sezione: …" per
   dare contesto ai chunk che non nominano l'argomento; il testo restituito è quello originale.
4. **Indice**: Chroma, distanza coseno, metadati `direttiva`, `titolo_direttiva`, `sezione`, `pagina`,
   `pagina_fine`, `fonte`.

**Pertinenza** (`search.py`): un passaggio è restituito se la similarità coseno è ≥ 0.82, oppure ≥ 0.78 e il
passaggio contiene più di metà delle parole significative della query (serve per le query di una sola parola,
es. "sale", che con e5 hanno similarità più basse). Se nessun passaggio è pertinente l'elenco è vuoto.

## Comandi

Dalla radice del repository:

```bash
python -m venv .venv
.venv\Scripts\activate                 # Linux/macOS: source .venv/bin/activate
pip install -e "./retrieval[test]"

python -m retrieval.ingest             # indicizza in retrieval/chroma_db (~13 min su CPU, la prima volta scarica il modello)
python -m retrieval.search "Quanto sale al giorno?" --direttiva 7 -k 3   # prova da riga di comando
cd retrieval && pytest                 # test
```

Opzioni di `retrieval.ingest`: `--se-vuota` (non rifà l'indice se esiste già), `--esporta chunks.jsonl`
(salva i chunk per ispezionarli).

## Configurazione

| Variabile | Predefinito | Note |
|---|---|---|
| `RAG_PDF_PATH` | `retrieval/dati/linee_guida_crea_2018.pdf` | |
| `CHROMA_PATH` | `retrieval/chroma_db` | database incorporato su disco |
| `CHROMA_HOST`, `CHROMA_PORT` | vuoto, `8000` | se `CHROMA_HOST` è impostato si usa un server Chroma esterno |
| `RAG_EMBEDDING_MODEL` | `intfloat/multilingual-e5-large` | cambiandolo va rifatta l'ingestion |
| `RAG_EMBEDDING_CACHE` | `retrieval/.cache/fastembed` | dove viene scaricato il modello |
| `RAG_CHUNK_MAX_CHARS`, `RAG_CHUNK_OVERLAP_CHARS` | `1200`, `200` | |
| `RAG_SOGLIA_PERTINENZA`, `RAG_SOGLIA_MINIMA` | `0.82`, `0.78` | |

## Valutazione

Indice: 1689 paragrafi → **839 chunk** (lunghezza mediana 1064 caratteri), 14 direttive (0–13).

**Recupero** – 22 domande con direttiva attesa nota (es. "Quanta acqua bisogna bere ogni giorno?" → direttiva 4):

| Modello di embedding | Dimensione | Direttiva giusta al 1° posto | tra i primi 3 | Indicizzazione |
|---|---|---|---|---|
| `intfloat/multilingual-e5-large` (**scelto**) | 2,2 GB | 17/22 | **21/22** | ~13 min |
| `paraphrase-multilingual-mpnet-base-v2` | 1 GB | 14/22 | 18/22 | ~5 min |

La maggior parte dei "mancati" al 1° posto sono comunque passaggi corretti di un'altra direttiva
(es. "Gli integratori sono utili per chi fa sport?" → direttiva 10, sezione "Integratori per lo sportivo").

**Pertinenza**:

| Insieme di prova | Esito |
|---|---|
| 34 richieste in tema (22 domande + 12 parole chiave come "sale", "legumi", "nutri-score") | 34/34 con risultati |
| 14 richieste fuori tema (auto, calcio, Python, meteo, carrello elevatore, …) | 13/14 senza risultati |

L'unico falso positivo è "gomma", che compare davvero nel documento (gomme da masticare tra i sostituti dello
zucchero). Le richieste estranee all'ambito vanno comunque rifiutate dall'agente: il filtro è una seconda difesa.

Test automatici: `tests/test_ricerca.py` (parsing, chunking, ricerca, filtri, errori) e `tests/test_linee_guida.py`
(adattatore, stessi casi dei test di `LineeGuidaProva`).

## Limiti noti

- **Tabelle**: linearizzate riga per riga ("Biscotti secchi 20 83 21…"); le intestazioni di colonna possono finire in
  un chunk diverso dai valori.
- **Figure**: il testo dentro le immagini non viene estratto (niente OCR).
- **Titoli**: il riconoscimento si basa sul font; nelle grandi tabelle della direttiva 9 alcune righe in maiuscolo
  diventano sezioni e qualche titolo conserva difetti del PDF ("Misurazionede lla composizione corporea").
- **Pagina**: è quella dove inizia il chunk; il chunk può proseguire fino a `pagina_fine`.
- **Soglie**: scelte in modo empirico; con e5 anche le domande fuori tema hanno similarità 0.72–0.81, quindi il
  margine è stretto. Le parole omonime (es. "gomma", "calcio") superano il filtro se compaiono nel documento.
- **Direttiva 0**: l'Introduzione è indicizzata come direttiva 0; il contratto prevede 1–13, quindi una citazione
  può risultare `[Direttiva 0, p. 15]`.
- **Tempi**: l'indicizzazione con e5-large è lenta su CPU (~13–14 minuti, solo al primo avvio).
- **Licenza del PDF**: il documento è pubblico e gratuito ma riporta "Tutti i diritti riservati".
