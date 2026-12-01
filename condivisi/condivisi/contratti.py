"""Contratto condiviso tra i componenti del progetto.

Qui sono definiti, una volta sola, tutti i formati di dati che passano
da un componente all'altro:

1. la richiesta che l'interfaccia manda all'agente (POST /chat);
2. i risultati degli strumenti MCP (letti dall'agente);
3. gli eventi SSE che l'agente manda all'interfaccia.

Se un nome di campo cambia, si cambia solo in questo file.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

# ---------------------------------------------------------------------------
# Costanti
# ---------------------------------------------------------------------------

# I 14 allergeni del Regolamento UE 1169/2011 (allegato II), con il nome
# "canonico" che usiamo in tutto il progetto.
ALLERGENI_CANONICI: tuple[str, ...] = (
    "glutine",
    "crostacei",
    "uova",
    "pesce",
    "arachidi",
    "soia",
    "latte",
    "frutta_a_guscio",
    "sedano",
    "senape",
    "sesamo",
    "solfiti",
    "lupini",
    "molluschi",
)

# Nome del documento da citare nelle fonti.
DOCUMENTO_LINEE_GUIDA = "Linee guida per una sana alimentazione (CREA, 2018)"

# Codici di errore che l'agente può restituire all'interfaccia.
CodiceErrore = Literal[
    "modello_non_raggiungibile",
    "strumento_non_disponibile",
    "limite_iterazioni",
    "contesto_troppo_lungo",
    "richiesta_non_valida",
    "errore_interno",
]

# Possibili esiti della verifica di un allergene.
EsitoVerifica = Literal["presente", "tracce", "assente", "non_verificabile"]


# ---------------------------------------------------------------------------
# 1. Richiesta dell'interfaccia all'agente
# ---------------------------------------------------------------------------


class MessaggioChat(BaseModel):
    """Un messaggio della cronologia (solo testo, niente strumenti)."""

    ruolo: Literal["utente", "assistente"]
    contenuto: str = Field(min_length=1)

    @field_validator("contenuto")
    @classmethod
    def non_solo_spazi(cls, contenuto: str) -> str:
        # Un messaggio di soli spazi o a capo è vuoto quanto "": lo rifiutiamo.
        # Il testo resta com'è, controlliamo soltanto.
        if not contenuto.strip():
            raise ValueError("il messaggio non può contenere solo spazi")
        return contenuto


class ProdottoRecente(BaseModel):
    """Un prodotto visto di recente nella conversazione."""

    codice_a_barre: str
    nome: str


class RichiestaChat(BaseModel):
    """Corpo della richiesta POST /chat."""

    messaggi: list[MessaggioChat] = Field(min_length=1)
    allergeni_utente: list[str] = []
    prodotti_recenti: list[ProdottoRecente] = []

    @field_validator("messaggi")
    @classmethod
    def ultimo_messaggio_utente(cls, messaggi: list[MessaggioChat]) -> list[MessaggioChat]:
        # L'ultimo messaggio è la domanda a cui l'agente deve rispondere.
        if messaggi[-1].ruolo != "utente":
            raise ValueError("l'ultimo messaggio deve essere dell'utente")
        return messaggi


# ---------------------------------------------------------------------------
# 2. Dati restituiti dagli strumenti MCP
# ---------------------------------------------------------------------------


class ValoriNutrizionali(BaseModel):
    """Valori per 100 g. None = dato non disponibile (mai inventato)."""

    energia_kcal: float | None = None
    grassi: float | None = None
    zuccheri: float | None = None
    sale: float | None = None
    proteine: float | None = None


class Prodotto(BaseModel):
    """Un prodotto del catalogo."""

    codice_a_barre: str
    nome: str
    marca: str
    categoria: str
    nutriscore: str | None
    valori_100g: ValoriNutrizionali


class EsitoAllergene(BaseModel):
    """Esito della verifica di un singolo allergene su un prodotto."""

    allergene: str
    esito: EsitoVerifica
    campo: Literal["allergens_tags", "traces_tags"] | None
    dettaglio: str


class Passaggio(BaseModel):
    """Un passaggio delle linee guida restituito dalla ricerca."""

    testo: str
    direttiva: int
    titolo_direttiva: str
    sezione: str
    pagina: int
    punteggio: float


class RisultatoProdotti(BaseModel):
    """Risultato positivo di cerca_prodotto."""

    esito: Literal["ok"] = "ok"
    prodotti: list[Prodotto]


class RisultatoAllergeni(BaseModel):
    """Risultato positivo di verifica_allergeni."""

    esito: Literal["ok"] = "ok"
    prodotto: ProdottoRecente
    marca: str
    esiti: list[EsitoAllergene]


class RisultatoPassaggi(BaseModel):
    """Risultato positivo di cerca_linee_guida."""

    esito: Literal["ok"] = "ok"
    passaggi: list[Passaggio]


class RisultatoErrore(BaseModel):
    """Errore "di dominio" di uno strumento: un risultato normale, non un'eccezione."""

    esito: Literal["errore"] = "errore"
    codice: str
    messaggio: str
    suggerimenti: list[str] = []
    esiti: list[EsitoAllergene] = []


# ---------------------------------------------------------------------------
# 3. Dati mostrati dall'interfaccia ed eventi SSE
# ---------------------------------------------------------------------------


class Fonte(BaseModel):
    """Una fonte citata sotto la risposta."""

    documento: str = DOCUMENTO_LINEE_GUIDA
    direttiva: int
    titolo_direttiva: str
    sezione: str
    pagina: int


class SchedaProdotto(BaseModel):
    """Scheda di un prodotto, mostrata come componente grafico."""

    codice_a_barre: str
    nome: str
    marca: str
    nutriscore: str | None
    valori_100g: ValoriNutrizionali
    allergeni: list[EsitoAllergene] | None = None


class EventoStrumentoInizio(BaseModel):
    """L'agente ha iniziato a usare uno strumento."""

    id: str
    nome: str
    argomenti: dict


class EventoStrumentoFine(BaseModel):
    """Uno strumento ha terminato."""

    id: str
    nome: str
    esito: Literal["ok", "errore"]
    codice_errore: str | None = None
    durata_ms: int


class EventoToken(BaseModel):
    """Un pezzo di testo della risposta (streaming)."""

    testo: str


class EventoFonti(BaseModel):
    """Le fonti della risposta, inviate prima di 'fine'."""

    fonti: list[Fonte]


class EventoFine(BaseModel):
    """Ultimo evento di una risposta riuscita."""

    testo_completo: str
    allergeni_utente: list[str]
    prodotti_recenti: list[ProdottoRecente]
    schede_prodotto: list[SchedaProdotto]
    avvisi: list[str]


class EventoErrore(BaseModel):
    """Ultimo evento di una risposta finita in errore.

    Contiene anche i campi persistenti, così un allergene dichiarato
    in un turno finito in errore non va perso.
    """

    codice: CodiceErrore
    messaggio: str
    allergeni_utente: list[str]
    prodotti_recenti: list[ProdottoRecente]


# Nome dell'evento SSE ("event: ...") per ogni modello.
NOMI_EVENTI: dict[type, str] = {
    EventoStrumentoInizio: "strumento_inizio",
    EventoStrumentoFine: "strumento_fine",
    EventoToken: "token",
    EventoFonti: "fonti",
    EventoFine: "fine",
    EventoErrore: "errore",
}
