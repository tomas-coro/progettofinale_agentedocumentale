import uuid

FONTE = {"documento": "CREA", "direttiva": 6, "titolo_direttiva": "Zuccheri", "sezione": "x", "pagina": 41}
SCHEDA = {"codice_a_barre": "1", "nome": "Biscotti", "marca": "M", "nutriscore": "b", "valori_100g": {}, "allergeni": None}
USO = {"nome": "cerca_linee_guida", "argomenti": {}, "esito": "ok", "codice_errore": None, "durata_ms": 5}


def eventi_ok(allergeni=None, prodotti=None):
    return [
        ("strumento_inizio", {"id": "a1", "nome": "cerca_linee_guida", "argomenti": {}}),
        ("strumento_fine", {"id": "a1", "nome": "cerca_linee_guida", "esito": "ok", "codice_errore": None, "durata_ms": 5}),
        ("token", {"testo": "Ciao "}),
        ("token", {"testo": "mondo"}),
        ("fonti", {"fonti": [FONTE]}),
        ("fine", {
            "testo_completo": "Ciao mondo",
            "allergeni_utente": allergeni if allergeni is not None else [],
            "prodotti_recenti": prodotti if prodotti is not None else [],
            "schede_prodotto": [SCHEDA],
            "avvisi": [],
        }),
    ]


def test_crud_conversazioni(client):
    nuova = client.post("/api/chat")
    assert nuova.status_code == 201
    conv_id = nuova.json()["id"]
    assert [c["id"] for c in client.get("/api/chat").json()] == [conv_id]
    assert client.get(f"/api/chat/{conv_id}").json()["messaggi"] == []
    assert client.patch(f"/api/chat/{conv_id}", json={"titolo": "Spesa"}).json()["titolo"] == "Spesa"
    assert client.delete(f"/api/chat/{conv_id}").status_code == 204
    assert client.get(f"/api/chat/{conv_id}").status_code == 404


def test_elimina_sposta_nel_cestino_e_nasconde_dall_elenco(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.delete(f"/api/chat/{conv_id}").status_code == 204
    assert client.get("/api/chat").json() == []
    voci = client.get("/api/chat/cestino").json()
    assert [v["id"] for v in voci] == [conv_id]
    assert voci[0]["scade_il"] > voci[0]["eliminata_il"]


def test_conversazione_nel_cestino_non_si_apre_ne_si_usa(client):
    conv_id = client.post("/api/chat").json()["id"]
    client.delete(f"/api/chat/{conv_id}")
    assert client.get(f"/api/chat/{conv_id}").status_code == 404
    assert client.patch(f"/api/chat/{conv_id}", json={"titolo": "x"}).status_code == 404
    assert client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "ciao"}).status_code == 404
    assert client.delete(f"/api/chat/{conv_id}").status_code == 404


def test_ripristina_riporta_la_conversazione_in_elenco_con_i_messaggi(client, agente_finto):
    _, risposta = agente_finto
    risposta["eventi"] = eventi_ok()
    conv_id = client.post("/api/chat").json()["id"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "ciao"})
    client.delete(f"/api/chat/{conv_id}")
    r = client.post(f"/api/chat/{conv_id}/ripristina")
    assert r.status_code == 200 and r.json()["id"] == conv_id
    assert [c["id"] for c in client.get("/api/chat").json()] == [conv_id]
    assert client.get("/api/chat/cestino").json() == []
    assert len(client.get(f"/api/chat/{conv_id}").json()["messaggi"]) == 2


def test_ripristina_e_definitiva_solo_per_conversazioni_nel_cestino(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.post(f"/api/chat/{conv_id}/ripristina").status_code == 404
    assert client.delete(f"/api/chat/{conv_id}/definitiva").status_code == 404
    assert client.get(f"/api/chat/{conv_id}").status_code == 200


def test_elimina_definitiva_cancella_per_sempre(client):
    conv_id = client.post("/api/chat").json()["id"]
    client.delete(f"/api/chat/{conv_id}")
    assert client.delete(f"/api/chat/{conv_id}/definitiva").status_code == 204
    assert client.get("/api/chat/cestino").json() == []
    assert client.post(f"/api/chat/{conv_id}/ripristina").status_code == 404


def test_dopo_trenta_giorni_il_cestino_si_svuota_da_solo(client):
    from datetime import timedelta
    from app.repository import GIORNI_CESTINO
    vecchia = client.post("/api/chat").json()["id"]
    recente = client.post("/api/chat").json()["id"]
    client.delete(f"/api/chat/{vecchia}")
    client.delete(f"/api/chat/{recente}")
    repo = client.app.state.repo
    per_id = {str(i): c for i, c in repo.conversazioni.items()}
    per_id[vecchia]["eliminata_il"] -= timedelta(days=GIORNI_CESTINO, minutes=1)
    per_id[recente]["eliminata_il"] -= timedelta(days=GIORNI_CESTINO - 1)
    assert [v["id"] for v in client.get("/api/chat/cestino").json()] == [recente]
    assert client.post(f"/api/chat/{vecchia}/ripristina").status_code == 404


def test_fissa_e_togli_dai_fissati(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.get("/api/chat").json()[0]["fissata_il"] is None
    r = client.patch(f"/api/chat/{conv_id}", json={"fissata": True})
    assert r.status_code == 200 and r.json()["fissata_il"] is not None
    assert client.get("/api/chat").json()[0]["fissata_il"] is not None
    assert client.patch(f"/api/chat/{conv_id}", json={"fissata": False}).json()["fissata_il"] is None


def test_fissare_due_volte_non_cambia_la_data(client):
    conv_id = client.post("/api/chat").json()["id"]
    prima = client.patch(f"/api/chat/{conv_id}", json={"fissata": True}).json()["fissata_il"]
    assert client.patch(f"/api/chat/{conv_id}", json={"fissata": True}).json()["fissata_il"] == prima


def test_patch_puo_cambiare_titolo_e_fissata_insieme(client):
    conv_id = client.post("/api/chat").json()["id"]
    r = client.patch(f"/api/chat/{conv_id}", json={"titolo": " Spesa ", "fissata": True}).json()
    assert r["titolo"] == "Spesa" and r["fissata_il"] is not None


def test_patch_senza_campi_o_con_titolo_solo_spazi_e_rifiutato(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.patch(f"/api/chat/{conv_id}", json={}).status_code == 422
    assert client.patch(f"/api/chat/{conv_id}", json={"titolo": "   "}).status_code == 422


def test_fissata_resta_dopo_cestino_e_ripristino(client):
    conv_id = client.post("/api/chat").json()["id"]
    client.patch(f"/api/chat/{conv_id}", json={"fissata": True})
    client.delete(f"/api/chat/{conv_id}")
    assert client.patch(f"/api/chat/{conv_id}", json={"fissata": False}).status_code == 404
    assert client.post(f"/api/chat/{conv_id}/ripristina").json()["fissata_il"] is not None


def crea_fissate(client, n):
    ids = []
    for _ in range(n):
        conv_id = client.post("/api/chat").json()["id"]
        assert client.patch(f"/api/chat/{conv_id}", json={"fissata": True}).status_code == 200
        ids.append(conv_id)
    return ids


def fissate_in_ordine(client):
    righe = [c for c in client.get("/api/chat").json() if c["fissata_il"]]
    return [c["id"] for c in sorted(righe, key=lambda c: c["posizione_fissata"])]


def test_la_nuova_fissata_va_in_cima(client):
    a, b, c = crea_fissate(client, 3)
    assert fissate_in_ordine(client) == [c, b, a]


def test_limite_di_dieci_fissate(client):
    ids = crea_fissate(client, 10)
    undicesima = client.post("/api/chat").json()["id"]
    r = client.patch(f"/api/chat/{undicesima}", json={"fissata": True})
    assert r.status_code == 409 and "10" in r.json()["detail"]
    assert len(fissate_in_ordine(client)) == 10
    client.patch(f"/api/chat/{ids[0]}", json={"fissata": False})
    assert client.patch(f"/api/chat/{undicesima}", json={"fissata": True}).status_code == 200


def test_rifissare_una_gia_fissata_con_limite_pieno_non_da_errore(client):
    ids = crea_fissate(client, 10)
    assert client.patch(f"/api/chat/{ids[3]}", json={"fissata": True}).status_code == 200


def test_riordina_fissate(client):
    a, b, c = crea_fissate(client, 3)
    assert client.put("/api/chat/fissate/ordine", json={"ids": [a, c, b]}).status_code == 204
    assert fissate_in_ordine(client) == [a, c, b]


def test_riordino_con_elenco_sbagliato_e_rifiutato(client):
    a, b, c = crea_fissate(client, 3)
    for ids in ([a, b], [a, b, c, c], [a, b, uuid.uuid4().hex]):
        assert client.put("/api/chat/fissate/ordine", json={"ids": ids}).status_code in (409, 422)
    assert fissate_in_ordine(client) == [c, b, a]


def test_una_fissata_eliminata_non_conta_nel_limite_ne_nell_ordine(client):
    ids = crea_fissate(client, 10)
    client.delete(f"/api/chat/{ids[0]}")
    assert len(fissate_in_ordine(client)) == 9
    nuova = client.post("/api/chat").json()["id"]
    assert client.patch(f"/api/chat/{nuova}", json={"fissata": True}).status_code == 200
    assert client.put("/api/chat/fissate/ordine", json={"ids": fissate_in_ordine(client)}).status_code == 204


def test_ripristino_con_limite_pieno_torna_non_fissata(client):
    ids = crea_fissate(client, 10)
    client.delete(f"/api/chat/{ids[0]}")
    nuova = client.post("/api/chat").json()["id"]
    client.patch(f"/api/chat/{nuova}", json={"fissata": True})
    r = client.post(f"/api/chat/{ids[0]}/ripristina").json()
    assert r["fissata_il"] is None and r["posizione_fissata"] is None
    assert len(fissate_in_ordine(client)) == 10


def test_ripristino_con_posto_libero_torna_fissata_in_cima(client):
    a, b = crea_fissate(client, 2)
    client.delete(f"/api/chat/{a}")
    client.post(f"/api/chat/{a}/ripristina")
    assert fissate_in_ordine(client) == [a, b]


def test_ripristina_e_elimina_molte_insieme(client):
    ids = [client.post("/api/chat").json()["id"] for _ in range(4)]
    for i in ids:
        client.delete(f"/api/chat/{i}")
    assert client.post("/api/chat/cestino/ripristina", json={"ids": ids[:2]}).json() == {"eseguite": 2}
    assert sorted(c["id"] for c in client.get("/api/chat").json()) == sorted(ids[:2])
    assert client.post("/api/chat/cestino/elimina", json={"ids": ids[2:] + [ids[0]]}).json() == {"eseguite": 2}
    assert client.get("/api/chat/cestino").json() == []
    assert len(client.get("/api/chat").json()) == 2


def test_azioni_di_gruppo_rifiutano_elenco_vuoto(client):
    assert client.post("/api/chat/cestino/ripristina", json={"ids": []}).status_code == 422
    assert client.post("/api/chat/cestino/elimina", json={"ids": []}).status_code == 422


def test_conversazione_inesistente_da_404(client):
    falso = uuid.uuid4()
    assert client.get(f"/api/chat/{falso}").status_code == 404
    assert client.delete(f"/api/chat/{falso}").status_code == 404
    assert client.patch(f"/api/chat/{falso}", json={"fissata": True}).status_code == 404
    assert client.post(f"/api/chat/{falso}/ripristina").status_code == 404
    assert client.delete(f"/api/chat/{falso}/definitiva").status_code == 404
    assert client.post(f"/api/chat/{falso}/messaggi", json={"messaggio": "ciao"}).status_code == 404


def test_rinomina_vuota_rifiutata(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.patch(f"/api/chat/{conv_id}", json={"titolo": ""}).status_code == 422


def test_messaggio_vuoto_rifiutato(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": ""}).status_code == 422
    assert client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "   "}).status_code == 422


def test_invio_messaggio_salva_tutto(client, agente_finto):
    richieste, risposta = agente_finto
    risposta["eventi"] = eventi_ok()
    conv_id = client.post("/api/chat").json()["id"]

    r = client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "Quanto zucchero?"})
    assert r.status_code == 200
    assert "event: token" in r.text and "event: fine" in r.text

    conv = client.get(f"/api/chat/{conv_id}").json()
    assert conv["titolo"] == "Quanto zucchero?"
    utente, assistente = conv["messaggi"]
    assert utente["ruolo"] == "utente" and utente["contenuto"] == "Quanto zucchero?"
    assert assistente["contenuto"] == "Ciao mondo"
    assert assistente["fonti"] == [FONTE]
    assert assistente["schede_prodotto"] == [SCHEDA]
    assert assistente["strumenti"] == [USO]
    assert assistente["errore"] is False
    assert richieste[0] == {
        "messaggi": [{"ruolo": "utente", "contenuto": "Quanto zucchero?"}],
        "allergeni_utente": [],
        "prodotti_recenti": [],
    }


def test_secondo_turno_manda_cronologia_e_nuovo_messaggio(client, agente_finto):
    richieste, risposta = agente_finto
    risposta["eventi"] = eventi_ok()
    conv_id = client.post("/api/chat").json()["id"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert [m["contenuto"] for m in richieste[1]["messaggi"]] == ["uno", "Ciao mondo", "due"]
    assert richieste[1]["messaggi"][-1]["ruolo"] == "utente"


def test_errore_dell_agente_salvato_come_messaggio(client, agente_finto):
    _, risposta = agente_finto
    risposta["eventi"] = [("errore", {"codice": "modello_non_raggiungibile", "messaggio": "Modello spento"})]
    conv_id = client.post("/api/chat").json()["id"]
    r = client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "ciao"})
    assert "event: errore" in r.text
    ultimo = client.get(f"/api/chat/{conv_id}").json()["messaggi"][-1]
    assert ultimo["errore"] is True and ultimo["contenuto"] == "Modello spento"


def test_messaggi_in_errore_non_vanno_nella_cronologia(client, agente_finto):
    richieste, risposta = agente_finto
    risposta["eventi"] = [("errore", {"codice": "x", "messaggio": "ko"})]
    conv_id = client.post("/api/chat").json()["id"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = eventi_ok()
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert [m["contenuto"] for m in richieste[-1]["messaggi"]] == ["uno", "due"]


def test_flusso_chiuso_senza_fine_e_un_errore(client, agente_finto):
    _, risposta = agente_finto
    risposta["eventi"] = [("token", {"testo": "mezza"})]
    conv_id = client.post("/api/chat").json()["id"]
    r = client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "ciao"})
    assert "flusso_interrotto" in r.text
    assert client.get(f"/api/chat/{conv_id}").json()["messaggi"][-1]["errore"] is True


def test_agente_spento_da_errore_leggibile(client):
    conv_id = client.post("/api/chat").json()["id"]
    r = client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "ciao"})
    assert "agente_non_raggiungibile" in r.text
    ultimo = client.get(f"/api/chat/{conv_id}").json()["messaggi"][-1]
    assert ultimo["errore"] is True and "agente" in ultimo["contenuto"].lower()


def test_stato(client, agente_finto):
    dati = client.get("/api/stato").json()
    assert dati["backend"] == "ok" and dati["database"] == "ok" and dati["agente"] == "ok"


def eventi_con_allergeni(allergeni):
    return eventi_ok(allergeni=allergeni)


def test_allergeni_salvati_e_rimandati_al_turno_dopo(client, agente_finto):
    richieste, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["frutta a guscio"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "Sono allergico alla frutta a guscio"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["frutta a guscio"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "e i biscotti?"})
    assert richieste[0]["allergeni_utente"] == []
    assert richieste[1]["allergeni_utente"] == ["frutta a guscio"]


def test_allergeni_ritirati_dall_agente_vengono_aggiornati(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["latte", "uova"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = eventi_con_allergeni(["uova"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["uova"]


def test_fine_senza_allergeni_non_cancella_quelli_salvati(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["latte"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    senza_campo = eventi_ok()
    nome, fine = senza_campo[-1]
    senza_campo[-1] = (nome, {k: v for k, v in fine.items() if k != "allergeni_utente"})
    risposta["eventi"] = senza_campo
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["latte"]


def test_allergeni_non_validi_nel_fine_vengono_ignorati(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["latte"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = eventi_con_allergeni("latte")
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["latte"]


def test_errore_senza_campi_persistenti_non_tocca_gli_allergeni(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["latte"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = [("errore", {"codice": "errore_interno", "messaggio": "ko"})]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["latte"]


def test_errore_con_allergeni_li_salva(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = [("errore", {"codice": "limite_iterazioni", "messaggio": "ko", "allergeni_utente": ["uova"], "prodotti_recenti": []})]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "sono allergico alle uova"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["uova"]


PRODOTTO = {"codice_a_barre": "0000000000001", "nome": "Frollini Dorati"}


def test_prodotti_recenti_salvati_e_rimandati_al_turno_dopo(client, agente_finto):
    richieste, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_ok(prodotti=[PRODOTTO])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert richieste[0]["prodotti_recenti"] == []
    assert richieste[1]["prodotti_recenti"] == [PRODOTTO]


def test_prodotti_recenti_non_validi_vengono_ignorati(client, agente_finto):
    richieste, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_ok(prodotti=[PRODOTTO])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = eventi_ok(prodotti=[{"nome": "senza codice"}])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "tre"})
    assert richieste[2]["prodotti_recenti"] == [PRODOTTO]


def _chat_con(client, agente_finto, domanda):
    _, risposta = agente_finto
    risposta["eventi"] = eventi_ok()
    conv_id = client.post("/api/chat").json()["id"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": domanda})
    return conv_id


def test_cerca_trova_nel_titolo_e_nei_messaggi_senza_badare_ad_accenti_e_maiuscole(client, agente_finto):
    conv_id = _chat_con(client, agente_finto, "Sono CELIACO: posso mangiare i biscotti?")
    for q in ["celiaco", "BISCOTTI", "posso mangiare"]:
        r = client.get("/api/chat/cerca", params={"q": q})
        assert r.status_code == 200
        assert [x["id"] for x in r.json()] == [conv_id], q
    assert client.get("/api/chat/cerca", params={"q": "formaggio"}).json() == []
    assert client.get("/api/chat/cerca", params={"q": "più"}).json() == client.get("/api/chat/cerca", params={"q": "piu"}).json()


def test_cerca_restituisce_i_messaggi_trovati_e_cerca_anche_nel_cestino(client, agente_finto):
    conv_id = _chat_con(client, agente_finto, "Quanto zucchero al giorno?")
    r = client.get("/api/chat/cerca", params={"q": "zucchero"}).json()[0]
    assert r["nel_titolo"] is True and r["eliminata_il"] is None
    assert r["corrispondenze"] and r["corrispondenze"][0]["ruolo"] == "utente"
    client.delete(f"/api/chat/{conv_id}")
    r = client.get("/api/chat/cerca", params={"q": "zucchero"}).json()[0]
    assert r["id"] == conv_id and r["eliminata_il"] is not None


def test_cerca_tratta_percentuale_e_underscore_come_testo_e_rifiuta_query_corte(client, agente_finto):
    _chat_con(client, agente_finto, "ciao")
    assert client.get("/api/chat/cerca", params={"q": "%%"}).json() == []
    assert client.get("/api/chat/cerca", params={"q": "c_a"}).json() == []
    assert client.get("/api/chat/cerca", params={"q": "a"}).status_code == 422
    assert client.get("/api/chat/cerca").status_code == 422
    assert client.get("/api/chat/cerca", params={"q": "  a  "}).status_code == 422


def test_allergeni_si_possono_impostare_e_si_rileggono(client):
    conv_id = client.post("/api/chat").json()["id"]
    r = client.put(f"/api/chat/{conv_id}/allergeni", json={"allergeni": ["Glutine", "latte", "glutine", "altro:kiwi"]})
    assert r.status_code == 200
    assert r.json()["allergeni"] == ["glutine", "latte", "altro:kiwi"]
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["glutine", "latte", "altro:kiwi"]
    client.put(f"/api/chat/{conv_id}/allergeni", json={"allergeni": []})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == []


def test_allergeni_nomi_non_validi_o_chat_inesistente(client):
    conv_id = client.post("/api/chat").json()["id"]
    assert client.put(f"/api/chat/{conv_id}/allergeni", json={"allergeni": ["<b>x</b>"]}).status_code == 422
    assert client.put(f"/api/chat/{conv_id}/allergeni", json={"allergeni": "glutine"}).status_code == 422
    assert client.put(f"/api/chat/{uuid.uuid4()}/allergeni", json={"allergeni": ["latte"]}).status_code == 404
