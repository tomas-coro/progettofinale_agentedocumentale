"""Test dell'esecutore degli strumenti MCP, con strumenti finti (nessun server)."""

import pytest
from langchain_core.tools import StructuredTool, ToolException

from agente.client_mcp import ErroreServer, crea_esecutore
from agente.nodi.strumenti import ErroreArgomenti


def strumento(nome, funzione) -> StructuredTool:
    return StructuredTool.from_function(coroutine=funzione, name=nome, description="finto")


async def test_decodifica_il_json_dei_blocchi_di_testo():
    async def cerca(nome: str):
        # Così l'adattatore MCP restituisce il contenuto: una lista di blocchi di testo.
        return [{"type": "text", "text": '{"esito": "ok", "prodotti": []}'}]

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    assert await esegui("cerca_prodotto", {"nome": "x"}) == {"esito": "ok", "prodotti": []}


async def test_strumento_inesistente():
    esegui = crea_esecutore([])
    with pytest.raises(ErroreArgomenti):
        await esegui("inventato", {})


async def test_errore_dello_strumento_diventa_errore_argomenti():
    async def cerca(nome: str):
        raise ToolException("Input validation error: nome is required")

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    with pytest.raises(ErroreArgomenti, match="nome"):
        await esegui("cerca_prodotto", {"nome": "x"})


async def test_argomenti_che_non_rispettano_lo_schema():
    async def cerca(nome: str):
        return '{"esito": "ok", "prodotti": []}'

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)])
    with pytest.raises(ErroreArgomenti):
        await esegui("cerca_prodotto", {"marca": "x"})  # manca «nome»


async def test_guasto_tecnico_non_viene_nascosto():
    async def cerca(nome: str):
        raise ConnectionError("server giù")

    esegui = crea_esecutore([strumento("cerca_prodotto", cerca)], pausa_s=0)
    with pytest.raises(ConnectionError):
        await esegui("cerca_prodotto", {"nome": "x"})


# ---------------------------------------------------------------------------
# Nuovi tentativi in caso di guasto tecnico
# ---------------------------------------------------------------------------


def strumento_con_risposte(risposte: list) -> tuple[StructuredTool, list]:
    """Strumento finto che a ogni chiamata usa la risposta successiva della lista.

    Un'eccezione nella lista viene sollevata, una stringa viene restituita.
    Restituisce anche la lista delle chiamate ricevute, per contarle.
    """
    chiamate = []

    async def cerca(nome: str):
        risposta = risposte[len(chiamate)]
        chiamate.append(nome)
        if isinstance(risposta, Exception):
            raise risposta
        return risposta

    return strumento("cerca_prodotto", cerca), chiamate


OK = '{"esito": "ok", "prodotti": []}'
INTERNO = '{"esito": "errore", "codice": "errore_interno", "messaggio": "Errore interno del server: db rotto"}'


async def test_guasto_passeggero_superato_con_un_nuovo_tentativo():
    finto, chiamate = strumento_con_risposte([ConnectionError("server giù"), OK])
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    assert await esegui("cerca_prodotto", {"nome": "x"}) == {"esito": "ok", "prodotti": []}
    assert len(chiamate) == 2


async def test_guasto_persistente_dopo_tutti_i_tentativi():
    finto, chiamate = strumento_con_risposte([ConnectionError("server giù")] * 3)
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    with pytest.raises(ConnectionError):
        await esegui("cerca_prodotto", {"nome": "x"})
    assert len(chiamate) == 3  # la prima chiamata + 2 tentativi in più


async def test_errore_interno_passeggero_superato():
    finto, chiamate = strumento_con_risposte([INTERNO, OK])
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    assert await esegui("cerca_prodotto", {"nome": "x"}) == {"esito": "ok", "prodotti": []}
    assert len(chiamate) == 2


async def test_errore_interno_persistente_diventa_guasto_tecnico():
    finto, chiamate = strumento_con_risposte([INTERNO] * 3)
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    with pytest.raises(ErroreServer, match="db rotto"):
        await esegui("cerca_prodotto", {"nome": "x"})
    assert len(chiamate) == 3


async def test_argomenti_sbagliati_non_si_riprovano():
    finto, chiamate = strumento_con_risposte([ToolException("Input validation error")])
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    with pytest.raises(ErroreArgomenti):
        await esegui("cerca_prodotto", {"nome": "x"})
    assert len(chiamate) == 1


async def test_errore_di_dominio_non_si_riprova():
    nessuno = '{"esito": "errore", "codice": "nessun_prodotto", "messaggio": "Nessun prodotto."}'
    finto, chiamate = strumento_con_risposte([nessuno])
    esegui = crea_esecutore([finto], tentativi_extra=2, pausa_s=0)
    assert (await esegui("cerca_prodotto", {"nome": "x"}))["codice"] == "nessun_prodotto"
    assert len(chiamate) == 1
