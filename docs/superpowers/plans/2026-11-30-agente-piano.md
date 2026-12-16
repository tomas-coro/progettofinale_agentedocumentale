# Agente e strumenti (Traccia C) — Piano di implementazione

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Server MCP con gli strumenti della Traccia C e servizio agente LangGraph esposto via FastAPI con streaming SSE, funzionanti con dati di prova.

**Architecture:** Tre pacchetti Python nel repo: `condivisi` (modelli Pydantic del contratto e dei risultati degli strumenti), `server_mcp` (FastMCP su Streamable HTTP, catalogo SQLite e linee guida di prova), `agente` (grafo LangGraph + API FastAPI). Ogni nodo del grafo è creato da una funzione `crea_nodo_*` che riceve le sue dipendenze (modello, esecutore degli strumenti), così i test usano un modello finto e nessun test tocca la rete.

**Tech Stack:** Python 3.12, LangGraph, langchain-openai, langchain-mcp-adapters, mcp (FastMCP), FastAPI, pydantic, pydantic-settings, pytest, pytest-asyncio.

**Spec:** `specifiche/2026-11-30-agente-design.md` (nel repo: `docs/superpowers/specs/2026-11-30-agente-design.md`)

## Global Constraints

- Python 3.12; codice, nomi, commenti e messaggi in **italiano**; codice semplice e commentato: l'autrice deve saperlo spiegare riga per riga.
- Conventional commits con descrizione in italiano (es. `feat: aggiunto nodo router`).
- Nessun test usa LM Studio, il server MCP reale o la rete.
- Risultati degli strumenti: `{"esito": "ok", ...}` oppure `{"esito": "errore", "codice", "messaggio", ...}`; solo i guasti tecnici sono eccezioni.
- `verifica_allergeni`: «assente» solo se il prodotto ha ingredienti compilati; in ogni dubbio `non_verificabile`.
- Valori nutrizionali mancanti = `null`, mai inventati.
- Default di configurazione: `LMSTUDIO_BASE_URL=http://host.docker.internal:1234/v1`, `MODELLO=gemma-4-e4b`, `LLM_TIMEOUT_S=120`, `MCP_URL=http://mcp:8000/mcp`, `MAX_ITERAZIONI=6`, `CRONOLOGIA_MAX_MESSAGGI=6`, `CONTESTO_BUDGET_TOKEN=6000`, `PASSAGGIO_MAX_CARATTERI=800`, `PRODOTTI_RECENTI_MAX=5`.
- Codici di errore: `modello_non_raggiungibile`, `strumento_non_disponibile`, `limite_iterazioni`, `contesto_troppo_lungo`, `richiesta_non_valida`, `errore_interno`.
- Formato citazione nel testo: `[Direttiva N, p. X]`.
- Nomi di campi ed eventi del contratto definiti **solo** in `condivisi/condivisi/contratti.py`.

## Review Focus

1. Allergeni scritti dall'utente con maiuscole, spazi, singolare/plurale («Arachidi », «nocciola», «Uovo») → devono risolversi al nome canonico; un allergene sconosciuto → `non_verificabile`, mai `assente`. Test in Task 2.
2. Il modello chiama uno strumento con argomenti sbagliati o un nome inesistente → il grafo non si rompe: l'errore torna al modello come risultato. Test in Task 8.
3. LM Studio cade dopo che sono già stati inviati dei token → lo stream termina con un evento `errore` che contiene `allergeni_utente`. Test in Task 11.
4. `cerca_prodotto` con nome vuoto `""` o solo spazi → `parametri_non_validi`; con nome e codice entrambi presenti → vince il codice. Test in Task 5.
5. Richiesta con `messaggi` vuoto o ultimo messaggio dell'assistente → HTTP 422, nessuno stream. Test in Task 11.

---

## Struttura dei file

```
condivisi/
  pyproject.toml
  condivisi/__init__.py
  condivisi/contratti.py          # Task 1
  tests/test_contratti.py
server_mcp/
  pyproject.toml
  Dockerfile                      # Task 5
  dati/catalogo_prova.json        # Task 3
  dati/linee_guida_prova.json     # Task 4
  server_mcp/__init__.py
  server_mcp/allergeni.py         # Task 2
  server_mcp/catalogo.py          # Task 3
  server_mcp/linee_guida.py       # Task 4
  server_mcp/strumenti.py         # Task 5
  server_mcp/server.py            # Task 5
  tests/...
agente/
  pyproject.toml
  Dockerfile                      # Task 11
  agente/__init__.py
  agente/config.py                # Task 6
  agente/stato.py                 # Task 6
  agente/istruzioni.py            # Task 7
  agente/nodi/taglio_cronologia.py, router.py, rifiuto.py   # Task 7
  agente/nodi/agente.py, strumenti.py                       # Task 8
  agente/archi.py                 # Task 8
  agente/nodi/finalizza.py        # Task 9
  agente/nodi/errore.py, agente/grafo.py                    # Task 10
  agente/client_mcp.py, agente/modello.py, agente/api.py    # Task 11
  tests/finti.py                  # Task 7 (modello finto)
  tests/...
.env.example                      # Task 11
docs/superpowers/specs/2026-11-30-agente-design.md
```

Ambiente di sviluppo (una volta, dalla radice del repo):
```bash
python -m venv .venv && source .venv/Scripts/activate
pip install -e condivisi -e server_mcp -e agente pytest pytest-asyncio
```
`pytest-asyncio` in modalità `asyncio_mode = "auto"` (in `[tool.pytest.ini_options]` di ogni `pyproject.toml`).

---

### Task 0: Repository e branch

Precondizione: `main` presente su GitHub.

- [ ] **Step 1:** `git clone https://github.com/tomas-coro/progettofinale_agentedocumentale.git agente_spesa` (la cartella `agente_spesa` deve essere vuota).
- [ ] **Step 2:** `git checkout -b feature/agente` e leggere `docs/contratti.md` se presente su `feature/app`: annotare le differenze di nomi rispetto alla sezione 7 della specifica (si applicano in Task 1).
- [ ] **Step 3:** Copiare la specifica in `docs/superpowers/specs/2026-11-30-agente-design.md` e questo piano in `docs/superpowers/plans/2026-11-30-agente-piano.md`.
- [ ] **Step 4:** Commit e push
```bash
git add docs/superpowers
git commit -m "docs: aggiunte specifica e piano del componente agente"
git push -u origin feature/agente
```

---

### Task 1: Contratti condivisi

**Files:** Create `condivisi/pyproject.toml`, `condivisi/condivisi/__init__.py`, `condivisi/condivisi/contratti.py`; Test `condivisi/tests/test_contratti.py`

**Interfaces — Produces** (tutti `pydantic.BaseModel`):
- `MessaggioChat(ruolo: Literal["utente","assistente"], contenuto: str)` — `contenuto` non vuoto
- `ProdottoRecente(codice_a_barre: str, nome: str)`
- `RichiestaChat(messaggi: list[MessaggioChat], allergeni_utente: list[str] = [], prodotti_recenti: list[ProdottoRecente] = [])` — almeno un messaggio, l'ultimo con `ruolo="utente"`
- `ValoriNutrizionali(energia_kcal, grassi, zuccheri, sale, proteine: float | None)`
- `Prodotto(codice_a_barre: str, nome: str, marca: str, categoria: str, nutriscore: str | None, valori_100g: ValoriNutrizionali)`
- `EsitoAllergene(allergene: str, esito: Literal["presente","tracce","assente","non_verificabile"], campo: Literal["allergens_tags","traces_tags"] | None, dettaglio: str)`
- `Passaggio(testo: str, direttiva: int, titolo_direttiva: str, sezione: str, pagina: int, punteggio: float)`
- `Fonte(documento: str, direttiva: int, titolo_direttiva: str, sezione: str, pagina: int)` — `documento` vale sempre `"Linee guida per una sana alimentazione (CREA, 2018)"`
- `SchedaProdotto(codice_a_barre, nome, marca, nutriscore, valori_100g: ValoriNutrizionali, allergeni: list[EsitoAllergene] | None)`
- Risultati strumenti: `RisultatoProdotti(esito: Literal["ok"], prodotti: list[Prodotto])`, `RisultatoAllergeni(esito: Literal["ok"], prodotto: ProdottoRecente, marca: str, esiti: list[EsitoAllergene])`, `RisultatoPassaggi(esito: Literal["ok"], passaggi: list[Passaggio])`, `RisultatoErrore(esito: Literal["errore"], codice: str, messaggio: str, suggerimenti: list[str] = [], esiti: list[EsitoAllergene] = [])`
- `CodiceErrore = Literal[...]` con i 6 codici
- Eventi SSE: `EventoStrumentoInizio(id, nome, argomenti: dict)`, `EventoStrumentoFine(id, nome, esito: Literal["ok","errore"], codice_errore: str | None, durata_ms: int)`, `EventoToken(testo)`, `EventoFonti(fonti: list[Fonte])`, `EventoFine(testo_completo, allergeni_utente, prodotti_recenti, schede_prodotto, avvisi: list[str])`, `EventoErrore(codice: CodiceErrore, messaggio, allergeni_utente, prodotti_recenti)`
- `NOMI_EVENTI: dict[type, str]` → `"strumento_inizio"`, `"strumento_fine"`, `"token"`, `"fonti"`, `"fine"`, `"errore"`

- [ ] **Step 1: Test che falliscono**
```python
import pytest
from pydantic import ValidationError
from condivisi.contratti import RichiestaChat, EsitoAllergene, EventoErrore, NOMI_EVENTI

def test_richiesta_valida():
    r = RichiestaChat(messaggi=[{"ruolo": "utente", "contenuto": "ciao"}])
    assert r.allergeni_utente == [] and r.prodotti_recenti == []

@pytest.mark.parametrize("messaggi", [[], [{"ruolo": "assistente", "contenuto": "x"}],
                                      [{"ruolo": "utente", "contenuto": ""}]])
def test_richiesta_non_valida(messaggi):
    with pytest.raises(ValidationError):
        RichiestaChat(messaggi=messaggi)

def test_esito_allergene_rifiuta_valori_sconosciuti():
    with pytest.raises(ValidationError):
        EsitoAllergene(allergene="latte", esito="forse", campo=None, dettaglio="")

def test_evento_errore_porta_campi_persistenti():
    e = EventoErrore(codice="limite_iterazioni", messaggio="m", allergeni_utente=["latte"], prodotti_recenti=[])
    assert e.allergeni_utente == ["latte"] and NOMI_EVENTI[EventoErrore] == "errore"
```
- [ ] **Step 2:** `pytest condivisi -v` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 3:** Scrivere `pyproject.toml` (dipendenza `pydantic>=2`) e i modelli dell'elenco Interfaces in `contratti.py`, uno per classe, con docstring di una riga.
- [ ] **Step 4:** `pytest condivisi -v` → PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunti i modelli condivisi del contratto agente-interfaccia"`

---

### Task 2: Dizionario e verifica allergeni

**Files:** Create `server_mcp/pyproject.toml`, `server_mcp/server_mcp/__init__.py`, `server_mcp/server_mcp/allergeni.py`; Test `server_mcp/tests/test_allergeni.py`

**Interfaces:**
- Consumes: `EsitoAllergene` (Task 1)
- Produces:
  - `ALLERGENI: dict[str, dict]` — canonico → `{"tag": "en:...", "sinonimi": [...]}`, 14 voci: `glutine en:gluten`, `crostacei en:crustaceans`, `uova en:eggs`, `pesce en:fish`, `arachidi en:peanuts`, `soia en:soybeans`, `latte en:milk`, `frutta_a_guscio en:nuts`, `sedano en:celery`, `senape en:mustard`, `sesamo en:sesame-seeds`, `solfiti en:sulphur-dioxide-and-sulphites`, `lupini en:lupin`, `molluschi en:molluscs`. Sinonimi come da specifica 6.4 (singolare e plurale, es. «uovo», «nocciola»).
  - `risolvi_allergene(testo: str) -> str | None` — normalizza (minuscolo, strip, `_`→spazio) e restituisce il canonico; `None` se sconosciuto o con prefisso `altro:`.
  - `verifica(prodotto: dict, allergeni: list[str]) -> list[EsitoAllergene]` — `prodotto` ha chiavi `ingredienti: str | None`, `allergens_tags: list[str]`, `traces_tags: list[str]`. Il campo `allergene` dell'esito è la stringa ricevuta, invariata. Ordine delle regole: specifica 6.3.

- [ ] **Step 1: Test che falliscono**
```python
import pytest
from server_mcp.allergeni import risolvi_allergene, verifica

PROD = {"ingredienti": "farina, zucchero", "allergens_tags": ["en:gluten", "en:peanuts"], "traces_tags": ["en:nuts"]}

@pytest.mark.parametrize("testo,atteso", [("arachidi", "arachidi"), ("  Arachidi ", "arachidi"),
    ("nocciola", "frutta_a_guscio"), ("Uovo", "uova"), ("lattosio", "latte"),
    ("frutta_a_guscio", "frutta_a_guscio"), ("kiwi", None), ("altro:kiwi", None)])
def test_risolvi_allergene(testo, atteso):
    assert risolvi_allergene(testo) == atteso

def esito(prodotto, allergene):
    return verifica(prodotto, [allergene])[0]

def test_presente():
    e = esito(PROD, "arachidi"); assert (e.esito, e.campo) == ("presente", "allergens_tags")

def test_tracce():
    e = esito(PROD, "noci"); assert (e.esito, e.campo) == ("tracce", "traces_tags")

def test_assente_solo_con_ingredienti():
    assert esito(PROD, "latte").esito == "assente"

@pytest.mark.parametrize("ingredienti", [None, "", "   "])
def test_senza_ingredienti_non_verificabile(ingredienti):
    p = {**PROD, "ingredienti": ingredienti, "allergens_tags": [], "traces_tags": []}
    assert esito(p, "latte").esito == "non_verificabile"

def test_presente_vince_anche_senza_ingredienti():
    p = {**PROD, "ingredienti": None}
    assert esito(p, "arachidi").esito == "presente"

@pytest.mark.parametrize("a", ["kiwi", "altro:kiwi"])
def test_allergene_sconosciuto(a):
    e = esito(PROD, a)
    assert e.esito == "non_verificabile" and e.campo is None and e.allergene == a
```
- [ ] **Step 2:** `pytest server_mcp/tests/test_allergeni.py -v` → FAIL.
- [ ] **Step 3:** Implementare `ALLERGENI`, `risolvi_allergene`, `verifica` in `allergeni.py`. `pyproject.toml` con dipendenze `mcp`, `pydantic>=2`, `condivisi` (path locale). Il `dettaglio` per lo sconosciuto è «allergene non gestito: controlla l'elenco ingredienti in etichetta»; per i dati mancanti «ingredienti non disponibili per questo prodotto».
- [ ] **Step 4:** stesso comando → PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunta la verifica deterministica degli allergeni"`

---

### Task 3: Catalogo di prova

**Files:** Create `server_mcp/dati/catalogo_prova.json`, `server_mcp/server_mcp/catalogo.py`; Test `server_mcp/tests/test_catalogo.py`

**Interfaces:**
- Consumes: `Prodotto`, `ValoriNutrizionali` (Task 1)
- Produces:
  - `crea_db(percorso_json: Path, percorso_db: Path) -> None` — crea la tabella `prodotti` (schema in specifica 6.6; tag salvati come JSON) solo se `percorso_db` non esiste.
  - `class Catalogo(percorso_db: Path)` con `per_codice(codice: str) -> dict | None` e `cerca_per_nome(nome: str, categoria: str | None = None) -> list[dict]` (sottostringa case-insensitive su `nome` o `marca`). I `dict` hanno le colonne della tabella, con `allergens_tags`/`traces_tags` già decodificati in liste.
  - `a_prodotto(riga: dict) -> Prodotto`

Il JSON contiene 12 prodotti con nomi e marche **inventati** e codici fittizi (prefisso `000`), categorie `biscotti`, `cereali`, `yogurt`, `bevande`, e include i casi della specifica 6.6. Valori fissati che i test useranno:
- `0000000000001` «Frollini Dorati», marca «Forno Alfa», biscotti, Nutri-Score `d`, contiene arachidi in `allergens_tags`.
- `0000000000002` «Frollini Leggeri», marca «Forno Alfa», biscotti, Nutri-Score `b`, `en:nuts` solo in `traces_tags`.
- `0000000000003` «Biscotti Rustici», marca «Mulino Beta», biscotti, `ingredienti` `null`, tag vuoti.
- `0000000000004` «Yogurt Bianco», marca «Latteria Gamma», yogurt, `zuccheri` `null`.
- Almeno 6 prodotti il cui nome contiene «Cereali».

- [ ] **Step 1: Test che falliscono**
```python
from pathlib import Path
from server_mcp.catalogo import crea_db, Catalogo, a_prodotto

JSON = Path(__file__).parents[1] / "dati" / "catalogo_prova.json"

def catalogo(tmp_path):
    db = tmp_path / "c.db"; crea_db(JSON, db); return Catalogo(db)

def test_almeno_dodici_prodotti_e_per_codice(tmp_path):
    c = catalogo(tmp_path)
    assert "en:peanuts" in c.per_codice("0000000000001")["allergens_tags"]
    assert c.per_codice("9999") is None

def test_cerca_per_nome_case_insensitive_e_marca(tmp_path):
    c = catalogo(tmp_path)
    assert {r["codice_a_barre"] for r in c.cerca_per_nome("frollini")} == {"0000000000001", "0000000000002"}
    assert len(c.cerca_per_nome("forno alfa")) >= 2
    assert len(c.cerca_per_nome("cereali")) >= 6
    assert c.cerca_per_nome("frollini", categoria="yogurt") == []

def test_valore_mancante_resta_none(tmp_path):
    assert a_prodotto(catalogo(tmp_path).per_codice("0000000000004")).valori_100g.zuccheri is None

def test_crea_db_non_sovrascrive(tmp_path):
    db = tmp_path / "c.db"; crea_db(JSON, db); m = db.stat().st_mtime_ns
    crea_db(JSON, db); assert db.stat().st_mtime_ns == m
```
- [ ] **Step 2:** `pytest server_mcp/tests/test_catalogo.py -v` → FAIL.
- [ ] **Step 3:** Scrivere il JSON e `catalogo.py` con `sqlite3` della libreria standard (query parametrizzate, `LIKE` con `lower()`).
- [ ] **Step 4:** → PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunto il catalogo prodotti di prova su SQLite"`

---

### Task 4: Linee guida di prova

**Files:** Create `server_mcp/dati/linee_guida_prova.json`, `server_mcp/server_mcp/linee_guida.py`; Test `server_mcp/tests/test_linee_guida.py`

**Interfaces:**
- Consumes: `Passaggio` (Task 1)
- Produces: `class LineeGuidaProva(percorso_json: Path, max_caratteri: int = 800)` con `direttive() -> set[int]` e `cerca(query: str, direttiva: int | None = None, k: int = 4) -> list[Passaggio]`; costante `SOGLIA_PUNTEGGIO = 0.2`.

Punteggio: parole della query in minuscolo con almeno 3 lettere; punteggio = parole trovate in `testo + sezione + titolo_direttiva` / parole della query. Si scartano i passaggi sotto soglia, si ordina per punteggio decrescente, si restituiscono i primi `k` (massimo 8), testo troncato a `max_caratteri`. Il JSON ha 12 passaggi, ognuno con `testo` che inizia con `[PROVA]`; include un passaggio della direttiva 13 con sezione «Dolci» che contiene le parole «dolci» e «frequenza».

- [ ] **Step 1: Test che falliscono**
```python
from pathlib import Path
from server_mcp.linee_guida import LineeGuidaProva

L = LineeGuidaProva(Path(__file__).parents[1] / "dati" / "linee_guida_prova.json", max_caratteri=50)

def test_trova_dolci():
    p = L.cerca("frequenza consumo dolci")
    assert p and p[0].direttiva == 13 and p[0].testo.startswith("[PROVA]") and len(p[0].testo) <= 50

def test_filtro_direttiva_e_k():
    assert all(x.direttiva == 13 for x in L.cerca("dolci", direttiva=13))
    assert len(L.cerca("alimentazione", k=2)) <= 2
    assert len(L.cerca("alimentazione", k=50)) <= 8

def test_nessun_risultato():
    assert L.cerca("motore diesel turbo") == []

def test_direttive():
    assert 13 in L.direttive()
```
- [ ] **Step 2:** → FAIL. **Step 3:** implementare. **Step 4:** → PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunta la ricerca di prova nelle linee guida"`

---

### Task 5: Strumenti e server MCP

**Files:** Create `server_mcp/server_mcp/strumenti.py`, `server_mcp/server_mcp/server.py`, `server_mcp/Dockerfile`; Test `server_mcp/tests/test_strumenti.py`, `server_mcp/tests/test_server.py`

**Interfaces:**
- Consumes: Task 1–4.
- Produces:
  - `cerca_prodotto(catalogo: Catalogo, nome: str | None = None, codice_a_barre: str | None = None, categoria: str | None = None) -> RisultatoProdotti | RisultatoErrore` — codice ha precedenza sul nome; `MAX_CORRISPONDENZE = 5`.
  - `verifica_allergeni(catalogo: Catalogo, codice_a_barre: str, allergeni: list[str]) -> RisultatoAllergeni | RisultatoErrore`
  - `cerca_linee_guida(ricerca: LineeGuidaProva, query: str, direttiva: int | None = None, k: int = 4) -> RisultatoPassaggi | RisultatoErrore`
  - `crea_server(catalogo: Catalogo, ricerca: LineeGuidaProva) -> FastMCP` — registra i tre strumenti con **questi nomi** e con parametri senza `catalogo`/`ricerca`; restituiscono `model_dump()`.
  - `main()` — crea DB da `dati/catalogo_prova.json` in `/dati/catalogo.db` (percorso da variabile `CATALOGO_DB`, default `catalogo.db`) e avvia `streamable-http` su `0.0.0.0:8000`, percorso `/mcp`.

Codici di errore: `parametri_non_validi`, `nessun_prodotto`, `corrispondenze_eccessive` (con `suggerimenti` = primi 5 «nome (marca)»), `prodotto_inesistente`, `dati_allergeni_mancanti` (con `esiti` tutti `non_verificabile`), `nessun_risultato_pertinente`, `direttiva_inesistente`. Docstring degli strumenti (copia esatta, il modello li legge):
- `cerca_prodotto`: «Cerca prodotti alimentari nel catalogo per nome o codice a barre. Restituisce Nutri-Score e valori per 100 g. Non usarlo per gli allergeni: usa verifica_allergeni.»
- `verifica_allergeni`: «Verifica se un prodotto contiene gli allergeni indicati. Usalo SEMPRE quando l'utente ha dichiarato allergie o intolleranze. Serve il codice a barre ottenuto da cerca_prodotto.»
- `cerca_linee_guida`: «Cerca nelle Linee guida CREA 2018 per una sana alimentazione. Usalo per domande di educazione alimentare (frequenze di consumo, porzioni, consigli generali).»

- [ ] **Step 1: Test che falliscono (`test_strumenti.py`)**
```python
import pytest
from pathlib import Path
from server_mcp.catalogo import crea_db, Catalogo
from server_mcp.linee_guida import LineeGuidaProva
from server_mcp import strumenti as s

DATI = Path(__file__).parents[1] / "dati"

@pytest.fixture
def cat(tmp_path):
    crea_db(DATI / "catalogo_prova.json", tmp_path / "c.db"); return Catalogo(tmp_path / "c.db")

@pytest.mark.parametrize("nome", [None, "", "   "])
def test_parametri_non_validi(cat, nome):
    assert s.cerca_prodotto(cat, nome=nome).codice == "parametri_non_validi"

def test_codice_vince_sul_nome(cat):
    r = s.cerca_prodotto(cat, nome="cereali", codice_a_barre="0000000000001")
    assert r.esito == "ok" and [p.codice_a_barre for p in r.prodotti] == ["0000000000001"]

def test_nessun_prodotto_e_troppi(cat):
    assert s.cerca_prodotto(cat, nome="caviale").codice == "nessun_prodotto"
    r = s.cerca_prodotto(cat, nome="cereali")
    assert r.codice == "corrispondenze_eccessive" and len(r.suggerimenti) == 5

def test_verifica_allergeni(cat):
    r = s.verifica_allergeni(cat, "0000000000001", ["arachidi"])
    assert r.esito == "ok" and r.esiti[0].esito == "presente"
    assert s.verifica_allergeni(cat, "123", ["latte"]).codice == "prodotto_inesistente"
    r = s.verifica_allergeni(cat, "0000000000003", ["latte"])
    assert r.codice == "dati_allergeni_mancanti" and r.esiti[0].esito == "non_verificabile"

def test_linee_guida():
    L = LineeGuidaProva(DATI / "linee_guida_prova.json")
    assert s.cerca_linee_guida(L, "dolci frequenza").esito == "ok"
    assert s.cerca_linee_guida(L, "motore diesel").codice == "nessun_risultato_pertinente"
    assert s.cerca_linee_guida(L, "dolci", direttiva=99).codice == "direttiva_inesistente"
```
- [ ] **Step 2: Test del server (`test_server.py`)** — usa i metodi in-process di FastMCP, nessuna rete:
```python
import json
from server_mcp.server import crea_server
# fixture cat come sopra + ricerca
async def test_elenco_e_chiamata(cat, ricerca):
    srv = crea_server(cat, ricerca)
    nomi = {t.name for t in await srv.list_tools()}
    assert nomi == {"cerca_prodotto", "verifica_allergeni", "cerca_linee_guida"}
    risultato = await srv.call_tool("verifica_allergeni", {"codice_a_barre": "0000000000002", "allergeni": ["noci"]})
    assert "tracce" in json.dumps(risultato, default=str)
```
- [ ] **Step 3:** `pytest server_mcp -v` → FAIL.
- [ ] **Step 4:** Implementare `strumenti.py` e `server.py`. Dockerfile: `python:3.12-slim`, contesto di build = radice del repo, copia e installa `condivisi` e `server_mcp`, `CMD ["python", "-m", "server_mcp.server"]`, `EXPOSE 8000`.
- [ ] **Step 5:** `pytest server_mcp -v` → PASS. Verifica manuale: `python -m server_mcp.server` parte e stampa l'indirizzo su porta 8000.
- [ ] **Step 6:** `git commit -m "feat: aggiunto il server MCP con gli strumenti della traccia C"`

---

### Task 6: Configurazione e stato del grafo

**Files:** Create `agente/pyproject.toml`, `agente/agente/__init__.py`, `agente/agente/config.py`, `agente/agente/stato.py`; Test `agente/tests/test_stato.py`

**Interfaces — Produces:**
- `class Impostazioni(BaseSettings)` con i campi in minuscolo dei default di Global Constraints (`lmstudio_base_url`, `modello`, `llm_timeout_s`, `mcp_url`, `max_iterazioni`, `cronologia_max_messaggi`, `contesto_budget_token`, `passaggio_max_caratteri`, `prodotti_recenti_max`), lettura da `.env`.
- `unisci_allergeni(vecchi: list[str], nuovi: list[str]) -> list[str]`
- `aggiorna_prodotti_recenti(vecchi: list[dict], nuovi: list[dict], massimo: int) -> list[dict]` — un prodotto già presente si sposta in coda; tiene gli ultimi `massimo`.
- `class StatoAgente(TypedDict)` — campi della specifica 5.1 (`messaggi`, `allergeni_utente`, `prodotti_recenti`, `ambito`, `iterazioni`, `fonti`, `schede_prodotto`, `avvisi`, `errore`).

`pyproject.toml` dipendenze: `langgraph`, `langchain-openai`, `langchain-mcp-adapters`, `fastapi`, `uvicorn`, `pydantic-settings`, `httpx`, `condivisi`.

- [ ] **Step 1: Test**
```python
from agente.stato import unisci_allergeni, aggiorna_prodotti_recenti

def test_unisci_allergeni():
    assert unisci_allergeni(["arachidi"], ["latte", "arachidi"]) == ["arachidi", "latte"]
    assert unisci_allergeni(["arachidi"], []) == ["arachidi"]

def test_prodotti_recenti():
    a, b, c = ({"codice_a_barre": x, "nome": x} for x in "abc")
    assert aggiorna_prodotti_recenti([a, b], [a], 5) == [b, a]
    assert aggiorna_prodotti_recenti([a, b], [c], 2) == [b, c]
```
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunti configurazione e stato del grafo"`

---

### Task 7: Modello finto, istruzioni, nodi taglio cronologia / router / rifiuto

**Files:** Create `agente/tests/finti.py`, `agente/agente/istruzioni.py`, `agente/agente/nodi/__init__.py`, `agente/agente/nodi/taglio_cronologia.py`, `agente/agente/nodi/router.py`, `agente/agente/nodi/rifiuto.py`; Test `agente/tests/test_nodi_ingresso.py`

**Interfaces:**
- Consumes: `StatoAgente`, `unisci_allergeni` (Task 6); `risolvi_allergene` **non** viene importato (l'agente non dipende da `server_mcp`): il router restituisce già i canonici.
- Produces:
  - `tests/finti.py`: `class ModelloFinto(BaseChatModel)` costruito con `risposte: list[AIMessage]`, restituite in ordine; `bind_tools()` e `bind()` restituiscono `self`; `_stream` emette il `content` parola per parola come `AIMessageChunk` e le `tool_calls` nell'ultimo chunk come `tool_call_chunks`; registra in `self.chiamate` i messaggi ricevuti. `class ModelloRotto(BaseChatModel)` che solleva `openai.APIConnectionError`.
  - `istruzioni.py` costanti: `PROMPT_AGENTE` (con segnaposto `{allergeni}`), `PROMPT_ROUTER`, `TESTO_FUORI_AMBITO`, `TESTO_MEDICO`, `AVVISO_ETICHETTA`, `AVVISO_CITAZIONE`, `AVVISO_VERIFICA_AUTOMATICA` (segnaposto `{nome}`), `AVVISO_ERRORE_ALLERGENI`, `MESSAGGI_ERRORE: dict[str, str]` per i 6 codici. Contenuto: regole della specifica 5.2.
  - `stima_token(testo: str) -> int` = `len(testo) // 4` (in `taglio_cronologia.py`)
  - `crea_nodo_taglio(max_messaggi: int, budget_token: int, token_fissi: int)` → nodo async `(stato) -> dict`; restituisce `RemoveMessage` per i messaggi tolti, oppure `{"errore": "contesto_troppo_lungo"}`.
  - `class DecisioneRouter(BaseModel)`: `ambito`, `allergeni_nuovi: list[Literal[<14 canonici>]]`, `allergeni_altri: list[str]`
  - `crea_nodo_router(modello)` → nodo; legge l'ultimo messaggio utente e i due precedenti, chiama `modello.ainvoke`, valida il `content` JSON con `DecisioneRouter`; JSON non valido → `in_ambito`, nessun allergene; errori di connessione/timeout (`openai.APIConnectionError`, `openai.APITimeoutError`) → `errore="modello_non_raggiungibile"`. Restituisce `{"ambito", "allergeni_utente": allergeni_nuovi + ["altro:"+x.lower().strip() for x in allergeni_altri]}`.
  - `nodo_rifiuto(stato)` → `{"messaggi": [AIMessage(testo)]}` ed emette `{"evento": "token", "dati": {"testo": testo}}` con `get_stream_writer()`.

Convenzione eventi custom (vale per tutti i nodi): `writer({"evento": <nome SSE>, "dati": <dict>})`.

- [ ] **Step 1: Test** (i nodi si testano in un mini-grafo `StateGraph(StatoAgente)` con il solo nodo, così `get_stream_writer` funziona)
```python
from langchain_core.messages import AIMessage, HumanMessage
from tests.finti import ModelloFinto, ModelloRotto
from tests.aiuti import esegui_nodo   # helper: mini-grafo, restituisce (stato_finale, eventi_custom)

async def test_taglio_tiene_ultimi_messaggi():
    msgs = [HumanMessage(f"m{i}", id=str(i)) for i in range(10)]
    stato, _ = await esegui_nodo(crea_nodo_taglio(6, 6000, 0), {"messaggi": msgs})
    assert [m.content for m in stato["messaggi"]] == [f"m{i}" for i in range(3, 10)]

async def test_contesto_troppo_lungo():
    stato, _ = await esegui_nodo(crea_nodo_taglio(6, 10, 0), {"messaggi": [HumanMessage("x" * 400, id="1")]})
    assert stato["errore"] == "contesto_troppo_lungo"

async def test_router_allergeni_e_ambito():
    m = ModelloFinto([AIMessage('{"ambito":"in_ambito","allergeni_nuovi":["arachidi"],"allergeni_altri":["Kiwi"]}')])
    stato, _ = await esegui_nodo(crea_nodo_router(m), {"messaggi": [HumanMessage("allergico ad arachidi e kiwi")], "allergeni_utente": ["latte"]})
    assert stato["ambito"] == "in_ambito" and stato["allergeni_utente"] == ["latte", "arachidi", "altro:kiwi"]

async def test_router_json_rotto_va_in_ambito():
    stato, _ = await esegui_nodo(crea_nodo_router(ModelloFinto([AIMessage("boh")])), {"messaggi": [HumanMessage("ciao")]})
    assert stato["ambito"] == "in_ambito"

async def test_router_modello_irraggiungibile():
    stato, _ = await esegui_nodo(crea_nodo_router(ModelloRotto()), {"messaggi": [HumanMessage("ciao")]})
    assert stato["errore"] == "modello_non_raggiungibile"

async def test_rifiuto_medico_emette_token():
    stato, eventi = await esegui_nodo(nodo_rifiuto, {"messaggi": [HumanMessage("dieta per diabete")], "ambito": "medico"})
    assert stato["messaggi"][-1].content == TESTO_MEDICO and eventi == [{"evento": "token", "dati": {"testo": TESTO_MEDICO}}]
```
- [ ] **Step 2:** FAIL. **Step 3:** implementare `finti.py`, `aiuti.py` (helper `esegui_nodo(nodo, stato_iniziale)` che compila START→nodo→END e usa `astream(stream_mode=["values","custom"])`), `istruzioni.py` e i tre nodi. **Step 4:** PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunti i nodi di taglio cronologia, router e rifiuto"`

---

### Task 8: Nodo agente, nodo strumenti e archi

**Files:** Create `agente/agente/nodi/agente.py`, `agente/agente/nodi/strumenti.py`, `agente/agente/archi.py`; Test `agente/tests/test_ciclo.py`

**Interfaces:**
- Consumes: Task 6–7.
- Produces:
  - `class ErroreArgomenti(Exception)` in `nodi/strumenti.py` — l'esecutore la solleva quando la chiamata è sbagliata (argomenti non validi, strumento inesistente).
  - `Esecutore = Callable[[str, dict], Awaitable[dict]]` — prende nome e argomenti, restituisce il risultato JSON già decodificato.
  - `crea_nodo_agente(modello)` → nodo: prompt di sistema `PROMPT_AGENTE.format(allergeni=...)` ("nessuno" se vuoto, `altro:` rimosso nel testo) + `messaggi`; restituisce `{"messaggi": [risposta], "iterazioni": stato.get("iterazioni", 0) + 1}`; connessione/timeout → `errore="modello_non_raggiungibile"`.
  - `crea_nodo_strumenti(esegui: Esecutore)` → nodo: per ogni `tool_call` emette `strumento_inizio`, esegue, emette `strumento_fine` (`esito` preso dal risultato, `codice_errore`, `durata_ms`), aggiunge `ToolMessage(content=json.dumps(risultato), tool_call_id=..., name=...)`. `ErroreArgomenti` → `ToolMessage` con `{"esito":"errore","codice":"argomenti_non_validi","messaggio":str(e)}`. Qualsiasi altra eccezione → `{"errore": "strumento_non_disponibile"}`.
  - `archi.py`: `dopo_taglio(stato) -> str`, `dopo_router(stato) -> str`, `crea_dopo_agente(max_iterazioni: int)`, `dopo_strumenti(stato) -> str`; valori restituiti = nomi dei nodi `"router"`, `"agente"`, `"rifiuto"`, `"strumenti"`, `"finalizza"`, `"errore"`. Superamento del limite → l'arco restituisce `"errore"` e il nodo errore riceve il codice tramite `stato["iterazioni"] >= max` (vedi Task 10).

- [ ] **Step 1: Test**
```python
async def test_strumenti_emette_eventi_e_toolmessage():
    async def esegui(nome, arg): return {"esito": "ok", "prodotti": []}
    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "cerca_prodotto", "args": {"nome": "x"}}])
    stato, eventi = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert [e["evento"] for e in eventi] == ["strumento_inizio", "strumento_fine"]
    assert eventi[1]["dati"]["esito"] == "ok" and stato["messaggi"][-1].tool_call_id == "t1"

async def test_argomenti_sbagliati_tornano_al_modello():
    async def esegui(nome, arg): raise ErroreArgomenti("strumento inesistente: boh")
    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "boh", "args": {}}])
    stato, _ = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert "argomenti_non_validi" in stato["messaggi"][-1].content and not stato.get("errore")

async def test_server_giu():
    async def esegui(nome, arg): raise ConnectionError()
    msg = AIMessage("", tool_calls=[{"id": "t1", "name": "cerca_prodotto", "args": {}}])
    stato, _ = await esegui_nodo(crea_nodo_strumenti(esegui), {"messaggi": [msg]})
    assert stato["errore"] == "strumento_non_disponibile"

def test_archi():
    dopo_agente = crea_dopo_agente(6)
    con_tool = AIMessage("", tool_calls=[{"id": "1", "name": "x", "args": {}}])
    assert dopo_agente({"messaggi": [con_tool], "iterazioni": 5}) == "strumenti"
    assert dopo_agente({"messaggi": [con_tool], "iterazioni": 6}) == "errore"
    assert dopo_agente({"messaggi": [AIMessage("fine")], "iterazioni": 6}) == "finalizza"
    assert dopo_router({"ambito": "medico"}) == "rifiuto"
    assert dopo_router({"ambito": "in_ambito", "errore": "modello_non_raggiungibile"}) == "errore"

async def test_agente_mette_allergeni_nel_prompt():
    m = ModelloFinto([AIMessage("ok")])
    stato, _ = await esegui_nodo(crea_nodo_agente(m), {"messaggi": [HumanMessage("ciao")], "allergeni_utente": ["arachidi", "altro:kiwi"]})
    assert "arachidi" in m.chiamate[0][0].content and "kiwi" in m.chiamate[0][0].content and stato["iterazioni"] == 1
```
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunti il ciclo agente-strumenti e gli archi condizionali"`

---

### Task 9: Nodo finalizza

**Files:** Create `agente/agente/nodi/finalizza.py`; Test `agente/tests/test_finalizza.py`

**Interfaces:**
- Consumes: `Esecutore` (Task 8), `aggiorna_prodotti_recenti` (Task 6), modelli `Fonte`, `SchedaProdotto`, `RisultatoProdotti`, `RisultatoAllergeni`, `RisultatoPassaggi` (Task 1), avvisi di `istruzioni.py`.
- Produces: `crea_nodo_finalizza(esegui: Esecutore, prodotti_recenti_max: int)` → nodo che restituisce `fonti`, `schede_prodotto`, `avvisi`, `prodotti_recenti`; emette ogni avviso come evento `token` con testo `"\n\n> ⚠ " + avviso`. Funzioni interne testabili: `estrai_citazioni(testo: str) -> set[tuple[int, int]]` (regex `\[Direttiva (\d+), p\. (\d+)\]` → (direttiva, pagina)).

"Turno corrente" = i messaggi dopo l'ultimo `HumanMessage`. Algoritmo:
1. Fonti: passaggi dei `ToolMessage` di `cerca_linee_guida` con esito ok; citati → solo quelli; nessuna citazione → tutti; citazione senza passaggio → `AVVISO_CITAZIONE`.
2. Schede dai `ToolMessage` ok di `cerca_prodotto`, unite per codice con gli `esiti` di `verifica_allergeni`.
3. Se `allergeni_utente` non vuoto: per ogni scheda senza allergeni → `esegui("verifica_allergeni", ...)`; per ogni prodotto di `prodotti_recenti` nominato nel testo finale (case-insensitive) e senza scheda → `esegui("cerca_prodotto", {"codice_a_barre": ...})` + `verifica_allergeni`. Ogni verifica automatica → `AVVISO_VERIFICA_AUTOMATICA.format(nome=...)`. Eccezione dell'esecutore → allergeni della scheda tutti `non_verificabile` (dettaglio «verifica non riuscita»).
4. `AVVISO_ETICHETTA` se nel turno c'è almeno un `ToolMessage` di `cerca_prodotto` o `verifica_allergeni`, o se è stata fatta una verifica automatica.
5. `prodotti_recenti` aggiornati con le schede.

- [ ] **Step 1: Test**
```python
def turno(*messaggi): return {"messaggi": [HumanMessage("domanda"), *messaggi]}
def tm(nome, dati, i="t"): return ToolMessage(json.dumps(dati), tool_call_id=i, name=nome)

def test_estrai_citazioni():
    assert estrai_citazioni("vedi [Direttiva 13, p. 120] e [Direttiva 2, p. 5]") == {(13, 120), (2, 5)}

async def test_fonti_citate_e_citazione_inventata(passaggi_13_e_4):
    st = turno(tm("cerca_linee_guida", {"esito": "ok", "passaggi": passaggi_13_e_4}),
               AIMessage("Dolci raramente [Direttiva 13, p. 120]. Vedi [Direttiva 9, p. 1]"))
    stato, eventi = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert [f["direttiva"] for f in stato["fonti"]] == [13]
    assert AVVISO_CITAZIONE in stato["avvisi"] and AVVISO_ETICHETTA not in stato["avvisi"]

async def test_rete_di_sicurezza_turno_corrente(prodotto_1):
    chiamate = []
    async def esegui(nome, arg):
        chiamate.append(nome)
        return {"esito": "ok", "prodotto": {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}, "marca": "Forno Alfa",
               "esiti": [{"allergene": "arachidi", "esito": "presente", "campo": "allergens_tags", "dettaglio": ""}]}
    st = {**turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("Contiene zuccheri")),
          "allergeni_utente": ["arachidi"], "prodotti_recenti": []}
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui, 5), st)
    assert chiamate == ["verifica_allergeni"]
    assert stato["schede_prodotto"][0]["allergeni"][0]["esito"] == "presente"
    assert AVVISO_ETICHETTA in stato["avvisi"]
    assert stato["prodotti_recenti"][-1]["codice_a_barre"] == "0000000000001"

async def test_rete_di_sicurezza_prodotto_turno_precedente(prodotto_1):
    # nessuno strumento nel turno, ma il testo nomina un prodotto recente
    st = {**turno(AIMessage("I Frollini Dorati vanno bene")), "allergeni_utente": ["arachidi"],
          "prodotti_recenti": [{"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}]}
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_finto_prodotto_1, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"] is not None
    assert AVVISO_VERIFICA_AUTOMATICA.format(nome="Frollini Dorati") in stato["avvisi"]

async def test_verifica_fallita_non_verificabile(prodotto_1):
    async def esegui(nome, arg): raise ConnectionError()
    st = {**turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("x")),
          "allergeni_utente": ["latte"], "prodotti_recenti": []}
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"][0]["esito"] == "non_verificabile"

async def test_avvisi_emessi_come_token(prodotto_1):
    st = {**turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("x")),
          "allergeni_utente": [], "prodotti_recenti": []}
    stato, eventi = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert [e["dati"]["testo"] for e in eventi if e["evento"] == "token"] == ["\n\n> ⚠ " + a for a in stato["avvisi"]]
    assert stato["avvisi"] == [AVVISO_ETICHETTA]
```
(Le fixture `prodotto_1`, `passaggi_13_e_4`, `esegui_mai`, `esegui_finto_prodotto_1` vanno in `tests/conftest.py`, con i valori del catalogo di prova del Task 3.)
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** PASS.
- [ ] **Step 5:** `git commit -m "feat: aggiunto il nodo finalizza con fonti, schede e rete di sicurezza allergeni"`

---

### Task 10: Nodo errore e costruzione del grafo

**Files:** Create `agente/agente/nodi/errore.py`, `agente/agente/grafo.py`; Test `agente/tests/test_grafo.py`

**Interfaces:**
- Consumes: tutti i nodi e gli archi (Task 7–9), `Impostazioni` (Task 6).
- Produces:
  - `crea_nodo_errore(max_iterazioni: int)` → nodo: se `errore` è vuoto e `iterazioni >= max_iterazioni` imposta `limite_iterazioni`; se ancora vuoto `errore_interno`. Restituisce `{"errore": codice}`.
  - `costruisci_grafo(modello_agente, modello_router, esegui: Esecutore, imp: Impostazioni, token_fissi: int = 0)` → grafo compilato con i nodi `taglio_cronologia`, `router`, `rifiuto`, `agente`, `strumenti`, `finalizza`, `errore` e gli archi della specifica 5.3.

- [ ] **Step 1: Test dei percorsi completi** (modelli finti, `esegui` finto; helper `esegui_grafo(grafo, stato) -> (stato_finale, eventi_custom)`)
```python
async def test_fuori_ambito_non_chiama_agente():
    router = ModelloFinto([AIMessage('{"ambito":"fuori_ambito","allergeni_nuovi":[],"allergeni_altri":[]}')])
    agente = ModelloFinto([])
    stato, _ = await esegui_grafo(costruisci_grafo(agente, router, esegui_mai, Impostazioni()), domanda("meteo?"))
    assert stato["messaggi"][-1].content == TESTO_FUORI_AMBITO and agente.chiamate == []

async def test_percorso_con_strumento(prodotto_1):
    agente = ModelloFinto([AIMessage("", tool_calls=[{"id": "1", "name": "cerca_prodotto", "args": {"nome": "frollini dorati"}}]),
                           AIMessage("I Frollini Dorati hanno Nutri-Score D.")])
    stato, eventi = await esegui_grafo(costruisci_grafo(agente, router_in_ambito(), esegui_ok(prodotto_1), Impostazioni()), domanda("frollini?"))
    assert [e["evento"] for e in eventi][:2] == ["strumento_inizio", "strumento_fine"]
    assert stato["schede_prodotto"] and not stato.get("errore")

async def test_limite_iterazioni():
    chiamata = AIMessage("", tool_calls=[{"id": "1", "name": "cerca_prodotto", "args": {"nome": "x"}}])
    agente = ModelloFinto([chiamata] * 10)
    stato, _ = await esegui_grafo(costruisci_grafo(agente, router_in_ambito(), esegui_ok(None), Impostazioni(max_iterazioni=2)), domanda("x"))
    assert stato["errore"] == "limite_iterazioni"

async def test_modello_rotto():
    stato, _ = await esegui_grafo(costruisci_grafo(ModelloRotto(), router_in_ambito(), esegui_mai, Impostazioni()), domanda("x"))
    assert stato["errore"] == "modello_non_raggiungibile"
```
- [ ] **Step 2:** FAIL. **Step 3:** implementare. **Step 4:** `pytest agente -v` → PASS.
- [ ] **Step 5:** `git commit -m "feat: assemblato il grafo dell'agente"`

---

### Task 11: API FastAPI con SSE, client MCP, modello reale, Docker

**Files:** Create `agente/agente/api.py`, `agente/agente/client_mcp.py`, `agente/agente/modello.py`, `agente/Dockerfile`, `.env.example`; Test `agente/tests/test_api.py`

**Interfaces:**
- Consumes: `costruisci_grafo` (Task 10), contratti (Task 1), `ErroreArgomenti`/`Esecutore` (Task 8).
- Produces:
  - `crea_app(grafo, controlla_salute: Callable[[], Awaitable[dict]]) -> FastAPI` con `POST /chat` e `GET /salute`.
  - `formatta_sse(evento: BaseModel) -> str` = `f"event: {NOMI_EVENTI[type(evento)]}\ndata: {evento.model_dump_json()}\n\n"`.
  - `async carica_esecutore(url: str) -> tuple[list[BaseTool], Esecutore]` in `client_mcp.py`: `MultiServerMCPClient({"spesa": {"url": url, "transport": "streamable_http"}}).get_tools()`; l'esecutore cerca lo strumento per nome (assente → `ErroreArgomenti`), chiama `ainvoke(argomenti)`, converte `ToolException`/`ValidationError` in `ErroreArgomenti`, decodifica il JSON del risultato.
  - `crea_modelli(imp: Impostazioni, strumenti: list[BaseTool]) -> tuple[modello_agente, modello_router]` in `modello.py`: `ChatOpenAI(base_url=imp.lmstudio_base_url, api_key="lm-studio", model=imp.modello, timeout=imp.llm_timeout_s, streaming=True, temperature=0.2)`; agente = `.bind_tools(strumenti)`; router = `.bind(response_format={"type": "json_schema", "json_schema": {"name": "decisione", "schema": DecisioneRouter.model_json_schema()}})`.
  - `app` di produzione creata in `api.py` dentro `lifespan` (carica esecutore e modelli; se il server MCP non è raggiungibile all'avvio, riprova ogni 2 s fino a 30 s, poi parte comunque e `/chat` risponde con evento `errore strumento_non_disponibile`).

Flusso di `/chat`: valida `RichiestaChat` (errore → 422 di FastAPI), converte i messaggi in `HumanMessage`/`AIMessage`, stato iniziale con `iterazioni=0`, `avvisi=[]`, e itera `grafo.astream(stato, stream_mode=["messages", "custom", "values"])`:
- `messages`: chunk con `metadata["langgraph_node"] == "agente"` e `content` stringa non vuota → `EventoToken`;
- `custom`: `{"evento", "dati"}` → evento corrispondente;
- `values`: conserva l'ultimo stato.
Alla fine: se `errore` → `EventoErrore` (messaggio da `MESSAGGI_ERRORE`, più `AVVISO_ERRORE_ALLERGENI` se erano già usciti token e `allergeni_utente` non è vuoto); altrimenti `EventoFonti` poi `EventoFine` con `testo_completo` = concatenazione di tutti i token inviati. Un'eccezione imprevista durante lo stream → `EventoErrore(codice="errore_interno")`. `/salute`: `GET {lmstudio_base_url}/models` e `list_tools` MCP, timeout 3 s.

- [ ] **Step 1: Test**
```python
def eventi_sse(risposta) -> list[tuple[str, dict]]:  # helper: parse "event:/data:"
    ...

def test_sequenza_eventi(client_con_grafo_finto):
    r = client_con_grafo_finto.post("/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "frollini?"}]})
    nomi = [n for n, _ in eventi_sse(r)]
    assert "token" in nomi and nomi[-2:] == ["fonti", "fine"]
    fine = eventi_sse(r)[-1][1]
    assert fine["testo_completo"] == "".join(d["testo"] for n, d in eventi_sse(r) if n == "token")

@pytest.mark.parametrize("corpo", [{"messaggi": []}, {"messaggi": [{"ruolo": "assistente", "contenuto": "x"}]}])
def test_richiesta_non_valida_422(client_con_grafo_finto, corpo):
    assert client_con_grafo_finto.post("/chat", json=corpo).status_code == 422

def test_modello_cade_dopo_token(client_modello_che_cade_dopo_token):
    # ModelloFinto che emette alcuni token e poi solleva APIConnectionError
    r = client_modello_che_cade_dopo_token.post("/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "x"}],
                                                                "allergeni_utente": ["arachidi"]})
    nome, dati = eventi_sse(r)[-1]
    assert nome == "errore" and dati["codice"] == "modello_non_raggiungibile" and dati["allergeni_utente"] == ["arachidi"]
    assert AVVISO_ERRORE_ALLERGENI in dati["messaggio"]

def test_router_non_emette_token(client_con_grafo_finto):
    r = client_con_grafo_finto.post("/chat", json={"messaggi": [{"ruolo": "utente", "contenuto": "frollini?"}]})
    assert all("ambito" not in d["testo"] for n, d in eventi_sse(r) if n == "token")

def test_salute(client_salute_finta):
    assert client_salute_finta.get("/salute").json() == {"agente": "ok", "modello": "non_raggiungibile", "mcp": "ok"}
```
- [ ] **Step 2:** FAIL. **Step 3:** implementare `api.py`, `client_mcp.py`, `modello.py`; Dockerfile (`python:3.12-slim`, contesto = radice repo, installa `condivisi` e `agente`, `CMD ["uvicorn", "agente.api:app", "--host", "0.0.0.0", "--port", "8001"]`); `.env.example` con i valori di Global Constraints.
- [ ] **Step 4:** `pytest -v` dalla radice → tutti PASS.
- [ ] **Step 5: Verifica manuale con LM Studio** (non automatica): avviare LM Studio con Gemma 4 E4B e server attivo, `python -m server_mcp.server` in un terminale, `LMSTUDIO_BASE_URL=http://localhost:1234/v1 MCP_URL=http://localhost:8000/mcp uvicorn agente.api:app --port 8001` in un altro, poi
```bash
curl -N -X POST localhost:8001/chat -H "Content-Type: application/json" \
  -d '{"messaggi":[{"ruolo":"utente","contenuto":"Sono allergico alle arachidi, posso mangiare i Frollini Dorati?"}]}'
```
Atteso: eventi `strumento_inizio`/`strumento_fine` per `cerca_prodotto` e `verifica_allergeni`, `token` parola per parola, `fine` con una scheda il cui allergene `arachidi` è `presente`. Verificare anche `curl localhost:8001/salute`. Annotare eventuali problemi di Gemma (structured output del router, chiamate agli strumenti) come limiti noti.
- [ ] **Step 6:** `git commit -m "feat: aggiunta l'API con streaming SSE e il collegamento a LM Studio e al server MCP"` e `git push`.
- [ ] **Step 7:** Comunicare al collega dell'applicazione: snippet di compose per i servizi `mcp` (porta 8000) e `agente` (porta 8001, `extra_hosts: ["host.docker.internal:host-gateway"]`, `env_file: .env`, `depends_on: [mcp]`), contesto di build = radice del repo.
