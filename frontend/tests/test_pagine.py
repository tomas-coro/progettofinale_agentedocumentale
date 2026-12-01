import httpx

from tests.conftest import ALTRO_ID, ID, SCHEDA, messaggio


def conversazione(messaggi, allergeni_utente=None):
    return {"id": ID, "titolo": "Biscotti senza noci", "riassunto": None, "allergeni_utente": allergeni_utente or [],
            "creata_il": "2026-11-24T10:42:00+00:00", "aggiornata_il": "2026-11-24T10:42:00+00:00", "messaggi": messaggi}


def test_home_mostra_elenco_e_esempi(client, be):
    r = client.get("/")
    assert r.status_code == 200
    assert "Biscotti senza noci" in r.text and "Yogurt" in r.text
    assert "Cosa vuoi sapere sulla spesa?" in r.text
    assert 'data-conv=""' in r.text


def test_conversazione_con_messaggi(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio("utente", "Ciao"), messaggio(contenuto="**Risposta** utile")]))
    r = client.get(f"/c/{ID}")
    assert r.status_code == 200
    assert '<div class="u">Ciao</div>' in r.text
    assert "<strong>Risposta</strong>" in r.text
    assert f'data-conv="{ID}"' in r.text
    assert 'id="vuoto"' not in r.text


def test_conversazione_inesistente_pagina_404(client, be):
    r = client.get(f"/c/{ALTRO_ID}")
    assert r.status_code == 404
    assert "non esiste più" in r.text


def test_html_nei_messaggi_non_viene_eseguito(client, be):
    cattivo = '<script>alert(1)</script> <img src=x onerror=alert(2)>'
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio("utente", cattivo), messaggio(contenuto=cattivo)]))
    r = client.get(f"/c/{ID}")
    assert "<script>alert(1)" not in r.text
    assert "<img src=x" not in r.text


def test_scheda_prodotto_mostra_non_verificabile_mai_assente(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[SCHEDA])]))
    r = client.get(f"/c/{ID}")
    assert 'aria-label="Nutri-Score B"' in r.text
    assert "Latte: Non verificabile" in r.text
    assert "Frutta a guscio: Assente" in r.text
    assert "Glutine: Contiene" in r.text
    assert "18,5 g" in r.text and "430 kcal" in r.text


def test_esito_allergene_sconosciuto_diventa_non_verificabile(client, be):
    scheda = {**SCHEDA, "allergeni": [{"nome": "soia", "esito": "boh"}]}
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[scheda])]))
    assert "Soia: Non verificabile" in client.get(f"/c/{ID}").text


def test_nutriscore_assente_non_inventato(client, be):
    scheda = {**SCHEDA, "nutriscore": None}
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[scheda])]))
    r = client.get(f"/c/{ID}")
    assert "Nutri-Score non disponibile" in r.text and 'aria-label="Nutri-Score' not in r.text


def test_fonti_e_url_sicuri(client, be):
    fonti = [
        {"id": "lg-1", "documento": "CREA", "direttiva": "Dolci", "pagina": 41, "url": "https://esempio.it/x"},
        {"id": "lg-2", "documento": "Altro", "direttiva": None, "pagina": None, "url": "javascript:alert(1)"},
    ]
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(fonti=fonti)]))
    r = client.get(f"/c/{ID}")
    assert 'href="https://esempio.it/x"' in r.text and "p. 41" in r.text
    assert "javascript:" not in r.text


def test_strumenti_mostrati(client, be):
    uso = {"nome": "verifica_allergeni", "argomenti": {"codice_a_barre": "800"}, "esito": "ok", "durata_ms": 412}
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(strumenti=[uso])]))
    r = client.get(f"/c/{ID}")
    assert "Strumenti utilizzati (1)" in r.text and "412 ms" in r.text


def test_messaggio_di_errore_salvato(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(contenuto="Modello spento", errore=True)]))
    r = client.get(f"/c/{ID}")
    assert 'role="alert"' in r.text and "Modello spento" in r.text


def test_ultimo_messaggio_partial(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio("utente", "a"), messaggio(contenuto="ultima")]))
    r = client.get(f"/c/{ID}/ultimo")
    assert "ultima" in r.text and "<html" not in r.text


def test_backend_spento_mostra_errore_leggibile(client, monkeypatch):
    def giu(request):
        raise httpx.ConnectError("no")

    originale = httpx.AsyncClient
    monkeypatch.setattr("app.backend.httpx.AsyncClient", lambda *a, **k: originale(*a, **{**k, "transport": httpx.MockTransport(giu)}))
    r = client.get("/")
    assert r.status_code == 503 and "Servizio non raggiungibile" in r.text


def test_elimina_conversazione_corrente_torna_alla_home(client, be):
    be.imposta("DELETE", f"/api/chat/{ID}", None, stato=204)
    r = client.delete(f"/c/{ID}", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 204 and r.headers["HX-Redirect"] == "/"


def test_elimina_altra_conversazione_ridisegna_elenco(client, be):
    be.imposta("DELETE", f"/api/chat/{ALTRO_ID}", None, stato=204)
    r = client.delete(f"/c/{ALTRO_ID}", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert f'<li class="cv" aria-current="true">' in r.text


def test_nuova_conversazione_restituisce_id(client, be):
    be.imposta("POST", "/api/chat", {"id": ID, "titolo": "", "aggiornata_il": "2026-11-24T10:42:00+00:00"}, stato=201)
    r = client.post("/c")
    assert r.status_code == 201 and r.json() == {"id": ID}


def test_invio_inoltra_lo_stream_del_backend(client, be):
    be.stream = b'event: token\ndata: {"testo": "Ciao"}\n\nevent: fine\ndata: {"strumenti_usati": [], "riassunto": null}\n\n'
    r = client.post(f"/c/{ID}/invia", data={"messaggio": "ciao"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    assert "event: token" in r.text and "event: fine" in r.text


def test_stato_ok_e_degradato(client, be):
    be.imposta("GET", "/api/stato", {"backend": "ok", "database": "ok", "agente": "ok", "modello": "ok"})
    assert "Servizi attivi" in client.get("/stato").text
    be.imposta("GET", "/api/stato", {"backend": "ok", "database": "ok", "agente": "ok", "modello": "non_disponibile"})
    assert "Non disponibili: modello" in client.get("/stato").text


def test_filtri_data():
    from datetime import datetime, timezone
    from app.formati import quando
    adesso = datetime(2026, 11, 24, 12, 0, tzinfo=timezone.utc)
    assert quando("2026-11-24T09:42:00+00:00", adesso) == "oggi, 10:42"
    assert quando("2026-11-23T09:42:00+00:00", adesso) == "ieri, 10:42"
    assert quando("2026-11-18T09:42:00+00:00", adesso) == "18 novembre"


def test_valori_nutrizionali_in_ordine_fisso():
    from app.formati import righe_100g
    mescolati = {"sale": 0.6, "grassi": 15, "zuccheri": 18, "energia_kcal": 430, "xyz": 1}
    assert [r[0] for r in righe_100g(mescolati)] == ["Energia", "Grassi", "Zuccheri", "Sale", "Xyz"]


def test_render_schede_in_streaming_usa_lo_stesso_componente(client):
    r = client.post("/render/schede", json={"schede": [SCHEDA], "allergeni_utente": ["glutine"]})
    assert r.status_code == 200
    assert "Non verificabile" in r.text and 'aria-label="Nutri-Score B"' in r.text
    assert "Da evitare" in r.text and "Contiene glutine, che hai dichiarato" in r.text


def test_render_schede_senza_allergeni_dichiarati_non_da_verdetto(client):
    r = client.post("/render/schede", json={"schede": [SCHEDA], "allergeni_utente": []})
    assert 'class="stamp' not in r.text and "Biscotti integrali" in r.text


def test_render_fonti_in_streaming_scarta_url_non_sicuri_ed_esegue_html_no(client):
    fonte = {"id": "lg-1", "documento": "<script>x</script>", "url": "javascript:alert(1)"}
    r = client.post("/render/fonti", json={"fonti": [fonte], "testo": "ok [lg-1]"})
    assert r.status_code == 200
    assert "<script>" not in r.text and "javascript:" not in r.text and '<span class="nn">1</span>' in r.text


def test_render_con_corpo_non_valido_da_422(client):
    assert client.post("/render/fonti", json=[]).status_code == 422
    assert client.post("/render/fonti", json={"fonti": "x"}).status_code == 422
    assert client.post("/render/fonti", json={"fonti": [], "testo": 5}).status_code == 422
    assert client.post("/render/schede", json={"schede": ["testo"]}).status_code == 422
    assert client.post("/render/schede", json={"schede": [], "allergeni_utente": [1]}).status_code == 422


def test_render_elenco_vuoto_non_produce_html(client):
    assert client.post("/render/fonti", json={"fonti": []}).text.strip() == ""
    assert client.post("/render/schede", json={"schede": []}).text.strip() == ""


def test_pagina_mostra_il_verdetto_con_gli_allergeni_della_conversazione(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[SCHEDA])], ["glutine"]))
    r = client.get(f"/c/{ID}")
    assert "Da evitare" in r.text and 'class="bgrid con-margine"' in r.text


def test_pagina_senza_allergeni_dichiarati_non_mostra_verdetto(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[SCHEDA])]))
    assert 'class="stamp' not in client.get(f"/c/{ID}").text


def test_ultimo_messaggio_ha_il_verdetto(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[SCHEDA])], ["latte"]))
    assert "Non verificabile" in client.get(f"/c/{ID}/ultimo").text


def test_risposta_senza_schede_non_riserva_il_margine(client, be):
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(contenuto="solo testo")]))
    r = client.get(f"/c/{ID}")
    assert 'class="bgrid"' in r.text and "con-margine" not in r.text


FONTI = [{"id": "lg-1", "documento": "A"}, {"id": "lg-2", "documento": "B"}, {"id": "lg-3", "documento": "C"}]


def test_citazioni_numerate_per_prima_comparsa_nel_testo():
    from app.formati import markdown
    html = str(markdown("Prima [lg-2], poi [lg-1], ancora [lg-2].", FONTI))
    assert html.count('class="cit"') == 3
    assert 'data-id="lg-2" data-n="1"' in html and 'data-id="lg-1" data-n="2"' in html
    assert html.index('data-n="1"') < html.index('data-n="2"') < html.rindex('data-n="1"')


def test_citazione_senza_fonte_resta_testo_e_non_inventa_note():
    from app.formati import markdown, note
    html = str(markdown("Dato [xx-9] e [lg-1].", FONTI))
    assert "[xx-9]" in html and html.count('class="cit"') == 1
    assert [r["fonte"]["id"] for r in note(FONTI, "Dato [xx-9] e [lg-1].")][0] == "lg-1"


def test_citazioni_dentro_codice_non_diventano_numeri():
    from app.formati import markdown
    html = str(markdown("Scrivi `[lg-1]` ma anche [lg-2].", FONTI))
    assert "<code>[lg-1]</code>" in html and html.count('class="cit"') == 1


def test_note_ordinate_come_le_citazioni_poi_le_non_citate():
    from app.formati import note
    righe = note(FONTI, "Vale [lg-3] e [lg-1].")
    assert [(r["n"], r["fonte"]["id"], r["citata"]) for r in righe] == [(1, "lg-3", True), (2, "lg-1", True), (3, "lg-2", False)]


def test_citazioni_senza_fonti_non_cambiano_il_testo():
    from app.formati import markdown
    assert "[lg-1]" in str(markdown("Vedi [lg-1].", []))
    assert "[lg-1]" in str(markdown("Vedi [lg-1]."))


def scheda_con(*coppie):
    return {"allergeni": [{"nome": n, "esito": e} for n, e in coppie]}


def test_verdetto_assente_senza_allergeni_dichiarati():
    from app.formati import verdetto
    assert verdetto(scheda_con(("glutine", "contiene")), []) is None
    assert verdetto(scheda_con(("glutine", "contiene")), None) is None


def test_verdetto_rosso_se_contiene_un_allergene_dichiarato():
    from app.formati import verdetto
    v = verdetto(scheda_con(("glutine", "contiene"), ("latte", "assente")), ["Glutine", "latte"])
    assert v["classe"] == "presente" and v["titolo"] == "Da evitare" and "glutine" in v["dettaglio"]


def test_verdetto_elenca_piu_allergeni_presenti():
    from app.formati import verdetto
    v = verdetto(scheda_con(("glutine", "contiene"), ("latte", "contiene")), ["glutine", "latte"])
    assert v["dettaglio"] == "Contiene glutine e latte, che hai dichiarato"


def test_verdetto_arancio_per_le_tracce():
    from app.formati import verdetto
    assert verdetto(scheda_con(("glutine", "tracce")), ["glutine"])["classe"] == "tracce"


def test_verdetto_grigio_se_il_dato_manca_o_non_e_verificabile():
    from app.formati import verdetto
    assert verdetto(scheda_con(("glutine", "non_verificabile")), ["glutine"])["classe"] == "nv"
    assert verdetto(scheda_con(("latte", "assente")), ["glutine"])["classe"] == "nv"
    assert verdetto({}, ["glutine"])["classe"] == "nv"
    assert verdetto(scheda_con(("glutine", "boh")), ["glutine"])["classe"] == "nv"


def test_verdetto_verde_solo_se_tutti_gli_allergeni_dichiarati_sono_assenti():
    from app.formati import verdetto
    ok = verdetto(scheda_con(("glutine", "assente"), ("latte", "assente")), ["glutine", "latte"])
    assert ok["classe"] == "assente" and ok["titolo"] == "Nessuna corrispondenza dichiarata"
    misto = verdetto(scheda_con(("glutine", "assente"), ("latte", "non_verificabile")), ["glutine", "latte"])
    assert misto["classe"] == "nv"
    assert verdetto(scheda_con(("glutine", "assente")), ["glutine", "uova"])["classe"] == "nv"
