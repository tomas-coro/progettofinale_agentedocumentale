"""Test del nodo `finalizza`: fonti, schede prodotto, rete di sicurezza, avvisi."""

import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agente.istruzioni import AVVISO_CITAZIONE, AVVISO_ETICHETTA, AVVISO_VERIFICA_AUTOMATICA
from agente.nodi.finalizza import crea_nodo_finalizza, estrai_citazioni
from tests.aiuti import esegui_nodo


def turno(*messaggi):
    """Stato con una domanda dell'utente seguita dai messaggi del turno."""
    return {"messaggi": [HumanMessage("domanda"), *messaggi]}


def tm(nome, dati, i="t"):
    """ToolMessage con il risultato JSON di uno strumento."""
    return ToolMessage(json.dumps(dati), tool_call_id=i, name=nome)


def test_estrai_citazioni():
    assert estrai_citazioni("vedi [Direttiva 13, p. 120] e [Direttiva 2, p. 5]") == {(13, 120), (2, 5)}


async def test_fonti_citate_e_citazione_inventata(passaggi_13_e_4, esegui_mai):
    st = turno(
        tm("cerca_linee_guida", {"esito": "ok", "passaggi": passaggi_13_e_4}),
        AIMessage("Dolci raramente [Direttiva 13, p. 120]. Vedi [Direttiva 9, p. 1]"),
    )
    stato, eventi = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert [f["direttiva"] for f in stato["fonti"]] == [13]
    assert AVVISO_CITAZIONE in stato["avvisi"] and AVVISO_ETICHETTA not in stato["avvisi"]


async def test_nessuna_citazione_mostra_tutte_le_fonti(passaggi_13_e_4, esegui_mai):
    st = turno(
        tm("cerca_linee_guida", {"esito": "ok", "passaggi": passaggi_13_e_4}),
        AIMessage("Bevi acqua e mangia sostenibile."),
    )
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert [f["direttiva"] for f in stato["fonti"]] == [13, 4]
    assert stato["avvisi"] == []


async def test_rete_di_sicurezza_turno_corrente(prodotto_1):
    chiamate = []

    async def esegui(nome, arg):
        chiamate.append(nome)
        return {
            "esito": "ok",
            "prodotto": {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"},
            "marca": "Forno Alfa",
            "esiti": [{"allergene": "arachidi", "esito": "presente", "campo": "allergens_tags", "dettaglio": ""}],
        }

    st = {
        **turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("Contiene zuccheri")),
        "allergeni_utente": ["arachidi"],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui, 5), st)
    assert chiamate == ["verifica_allergeni"]
    assert stato["schede_prodotto"][0]["allergeni"][0]["esito"] == "presente"
    assert AVVISO_ETICHETTA in stato["avvisi"]
    assert stato["prodotti_recenti"][-1]["codice_a_barre"] == "0000000000001"


async def test_verifica_gia_fatta_nel_turno_non_ripetuta(prodotto_1, esegui_mai):
    verifica = {
        "esito": "ok",
        "prodotto": {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"},
        "marca": "Forno Alfa",
        "esiti": [{"allergene": "latte", "esito": "presente", "campo": "allergens_tags", "dettaglio": ""}],
    }
    st = {
        **turno(
            tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}, "t1"),
            tm("verifica_allergeni", verifica, "t2"),
            AIMessage("Contiene latte"),
        ),
        "allergeni_utente": ["latte"],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"][0]["allergene"] == "latte"
    assert stato["avvisi"] == [AVVISO_ETICHETTA]


async def test_rete_di_sicurezza_prodotto_turno_precedente(esegui_finto_prodotto_1):
    # nessuno strumento nel turno, ma il testo nomina un prodotto recente
    st = {
        **turno(AIMessage("I Frollini Dorati vanno bene")),
        "allergeni_utente": ["arachidi"],
        "prodotti_recenti": [{"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_finto_prodotto_1, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"] is not None
    assert AVVISO_VERIFICA_AUTOMATICA.format(nome="Frollini Dorati") in stato["avvisi"]
    assert AVVISO_ETICHETTA in stato["avvisi"]


async def test_messaggi_di_turni_precedenti_ignorati(prodotto_1, esegui_mai):
    # Il cerca_prodotto è del turno prima: non deve produrre schede adesso.
    st = {
        "messaggi": [
            HumanMessage("prima domanda"),
            tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}),
            AIMessage("risposta"),
            HumanMessage("seconda domanda"),
            AIMessage("Ciao"),
        ],
        "allergeni_utente": [],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert stato["schede_prodotto"] == [] and stato["avvisi"] == []


async def test_verifica_fallita_non_verificabile(prodotto_1):
    async def esegui(nome, arg):
        raise ConnectionError()

    st = {
        **turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("x")),
        "allergeni_utente": ["latte"],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"][0]["esito"] == "non_verificabile"


async def test_avvisi_emessi_come_token(prodotto_1, esegui_mai):
    st = {
        **turno(tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}), AIMessage("x")),
        "allergeni_utente": [],
        "prodotti_recenti": [],
    }
    stato, eventi = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert [e["dati"]["testo"] for e in eventi if e["evento"] == "token"] == ["\n\n> ⚠ " + a for a in stato["avvisi"]]
    assert stato["avvisi"] == [AVVISO_ETICHETTA]


def verifica_fatta(allergene, esito="presente"):
    """Risultato di verifica_allergeni chiamato dal modello sui Frollini Dorati."""
    return {
        "esito": "ok",
        "prodotto": {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"},
        "marca": "Forno Alfa",
        "esiti": [{"allergene": allergene, "esito": esito, "campo": None, "dettaglio": ""}],
    }


async def test_allergene_altro_verificato_dal_modello_non_viene_sovrascritto(prodotto_1, esegui_mai):
    # Il router ha salvato «altro:uovo»; il modello ha verificato «uovo» (senza prefisso) → presente.
    st = {
        **turno(
            tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}, "t1"),
            tm("verifica_allergeni", verifica_fatta("uovo"), "t2"),
            AIMessage("Contiene uova."),
        ),
        "allergeni_utente": ["altro:uovo"],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert stato["schede_prodotto"][0]["allergeni"][0]["esito"] == "presente"
    assert stato["avvisi"] == [AVVISO_ETICHETTA]


async def test_allergene_altro_kiwi_non_riverificato(prodotto_1, esegui_mai):
    st = {
        **turno(
            tm("cerca_prodotto", {"esito": "ok", "prodotti": [prodotto_1]}, "t1"),
            tm("verifica_allergeni", verifica_fatta("Kiwi", "non_verificabile"), "t2"),
            AIMessage("Controlla l'etichetta."),
        ),
        "allergeni_utente": ["altro:kiwi"],
        "prodotti_recenti": [],
    }
    stato, _ = await esegui_nodo(crea_nodo_finalizza(esegui_mai, 5), st)
    assert stato["avvisi"] == [AVVISO_ETICHETTA]
