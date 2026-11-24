import uuid

FONTE = {"id": "lg-03.2", "documento": "CREA", "direttiva": "Dolci", "sezione": "x", "pagina": 41, "url": None}
SCHEDA = {"codice_a_barre": "1", "nome": "Biscotti", "nutriscore": "B", "allergeni": []}
USO = {"nome": "cerca_linee_guida", "argomenti": {}, "esito": "ok", "durata_ms": 5}


def eventi_ok():
    return [
        ("strumento_inizio", {"nome": "cerca_linee_guida", "argomenti": {}}),
        ("strumento_fine", {"nome": "cerca_linee_guida", "esito": "ok", "durata_ms": 5}),
        ("token", {"testo": "Ciao "}),
        ("token", {"testo": "mondo"}),
        ("fonti", [FONTE]),
        ("schede_prodotto", [SCHEDA]),
        ("fine", {"strumenti_usati": [USO], "riassunto": "riassunto nuovo"}),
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


def test_conversazione_inesistente_da_404(client):
    falso = uuid.uuid4()
    assert client.get(f"/api/chat/{falso}").status_code == 404
    assert client.delete(f"/api/chat/{falso}").status_code == 404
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
    assert richieste[0] == {"messaggio": "Quanto zucchero?", "cronologia": [], "riassunto": None, "allergeni_utente": []}


def test_secondo_turno_manda_cronologia_e_riassunto(client, agente_finto):
    richieste, risposta = agente_finto
    risposta["eventi"] = eventi_ok()
    conv_id = client.post("/api/chat").json()["id"]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert richieste[1]["riassunto"] == "riassunto nuovo"
    assert [m["contenuto"] for m in richieste[1]["cronologia"]] == ["uno", "Ciao mondo"]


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
    assert [m["contenuto"] for m in richieste[-1]["cronologia"]] == ["uno"]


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
    eventi = eventi_ok()
    eventi[-1] = ("fine", {"strumenti_usati": [USO], "riassunto": None, "allergeni_utente": allergeni})
    return eventi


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
    risposta["eventi"] = eventi_ok()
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


def test_errore_non_tocca_gli_allergeni(client, agente_finto):
    _, risposta = agente_finto
    conv_id = client.post("/api/chat").json()["id"]
    risposta["eventi"] = eventi_con_allergeni(["latte"])
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "uno"})
    risposta["eventi"] = [("errore", {"codice": "errore_interno", "messaggio": "ko"})]
    client.post(f"/api/chat/{conv_id}/messaggi", json={"messaggio": "due"})
    assert client.get(f"/api/chat/{conv_id}").json()["allergeni_utente"] == ["latte"]
