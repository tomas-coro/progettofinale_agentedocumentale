"""I tre strumenti della traccia C, come normali funzioni Python.

Qui non c'è nulla di MCP: ogni funzione riceve le sue dipendenze (catalogo o
ricerca) e restituisce un modello del contratto. Gli errori "di dominio"
(prodotto non trovato, troppi risultati, ...) NON sono eccezioni ma risultati
`RisultatoErrore`, così il modello linguistico li legge e può reagire.
"""

from condivisi.contratti import (
    ProdottoRecente,
    RisultatoAllergeni,
    RisultatoErrore,
    RisultatoPassaggi,
    RisultatoProdotti,
)

from server_mcp.allergeni import verifica
from server_mcp.catalogo import Catalogo, a_prodotto
from server_mcp.linee_guida import LineeGuidaProva

# Oltre questo numero di risultati chiediamo all'utente di essere più preciso.
MAX_CORRISPONDENZE = 5

# Descrizioni lette dal modello linguistico per scegliere lo strumento giusto.
DESCRIZIONE_CERCA_PRODOTTO = (
    "Cerca prodotti alimentari nel catalogo per nome o codice a barre. "
    "Restituisce Nutri-Score e valori per 100 g. "
    "Non usarlo per gli allergeni: usa verifica_allergeni."
)
DESCRIZIONE_VERIFICA_ALLERGENI = (
    "Verifica se un prodotto contiene gli allergeni indicati. "
    "Usalo SEMPRE quando l'utente ha dichiarato allergie o intolleranze. "
    "Serve il codice a barre ottenuto da cerca_prodotto."
)
DESCRIZIONE_CERCA_LINEE_GUIDA = (
    "Cerca nelle Linee guida CREA 2018 per una sana alimentazione. "
    "Usalo per domande di educazione alimentare "
    "(frequenze di consumo, porzioni, consigli generali)."
)


def _errore(codice: str, messaggio: str, **altro) -> RisultatoErrore:
    """Scorciatoia per costruire un risultato di errore."""
    return RisultatoErrore(codice=codice, messaggio=messaggio, **altro)


def _vuoto(testo: str | None) -> bool:
    """Vero se il testo è assente o fatto solo di spazi."""
    return testo is None or not testo.strip()


def cerca_prodotto(
    catalogo: Catalogo,
    nome: str | None = None,
    codice_a_barre: str | None = None,
    categoria: str | None = None,
) -> RisultatoProdotti | RisultatoErrore:
    """Cerca per codice a barre (ha la precedenza) oppure per nome/marca."""
    # 1. Con il codice a barre la ricerca è esatta.
    if not _vuoto(codice_a_barre):
        riga = catalogo.per_codice(codice_a_barre.strip())
        if riga is None:
            return _errore("nessun_prodotto", f"Nessun prodotto con codice a barre {codice_a_barre}.")
        return RisultatoProdotti(prodotti=[a_prodotto(riga)])

    # 2. Senza codice serve almeno il nome.
    if _vuoto(nome):
        return _errore("parametri_non_validi", "Indica il nome del prodotto oppure il codice a barre.")

    righe = catalogo.cerca_per_nome(nome, categoria)
    if not righe:
        return _errore("nessun_prodotto", f"Nessun prodotto trovato per «{nome}».")

    # 3. Troppi risultati: proponiamo alcuni nomi per far scegliere l'utente.
    if len(righe) > MAX_CORRISPONDENZE:
        return _errore(
            "corrispondenze_eccessive",
            f"Trovati {len(righe)} prodotti per «{nome}»: chiedi all'utente di essere più preciso.",
            suggerimenti=[f"{r['nome']} ({r['marca']})" for r in righe[:MAX_CORRISPONDENZE]],
        )

    return RisultatoProdotti(prodotti=[a_prodotto(r) for r in righe])


def verifica_allergeni(
    catalogo: Catalogo, codice_a_barre: str, allergeni: list[str]
) -> RisultatoAllergeni | RisultatoErrore:
    """Verifica gli allergeni richiesti sul prodotto con quel codice a barre."""
    if _vuoto(codice_a_barre) or not allergeni:
        return _errore("parametri_non_validi", "Servono il codice a barre e almeno un allergene.")

    riga = catalogo.per_codice(codice_a_barre.strip())
    if riga is None:
        return _errore("prodotto_inesistente", f"Nessun prodotto con codice a barre {codice_a_barre}.")

    esiti = verifica(riga, allergeni)

    # Senza ingredienti segnaliamo l'errore, ma restituiamo comunque gli esiti.
    if _vuoto(riga["ingredienti"]):
        return _errore(
            "dati_allergeni_mancanti",
            f"Per «{riga['nome']}» non ci sono dati sugli ingredienti: controlla l'etichetta.",
            esiti=esiti,
        )

    return RisultatoAllergeni(
        prodotto=ProdottoRecente(codice_a_barre=riga["codice_a_barre"], nome=riga["nome"]),
        marca=riga["marca"],
        esiti=esiti,
    )


def cerca_linee_guida(
    ricerca: LineeGuidaProva, query: str, direttiva: int | None = None, k: int = 4
) -> RisultatoPassaggi | RisultatoErrore:
    """Cerca i passaggi delle linee guida pertinenti alla domanda."""
    if _vuoto(query):
        return _errore("parametri_non_validi", "La domanda di ricerca è vuota.")

    if direttiva is not None and direttiva not in ricerca.direttive():
        return _errore(
            "direttiva_inesistente",
            f"La direttiva {direttiva} non esiste. Direttive disponibili: {sorted(ricerca.direttive())}.",
        )

    passaggi = ricerca.cerca(query, direttiva, k)
    if not passaggi:
        return _errore(
            "nessun_risultato_pertinente",
            "Nessun passaggio pertinente nelle linee guida: dichiara che non ci sono evidenze.",
        )

    return RisultatoPassaggi(passaggi=passaggi)
