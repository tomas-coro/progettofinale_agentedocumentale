import httpx

from tests.conftest import ALTRO_ID, ID, SCHEDA, messaggio


def conversazione(messaggi):
    return {"id": ID, "titolo": "Biscotti senza noci", "riassunto": None,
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
    r = client.post("/render/schede", json=[SCHEDA])
    assert r.status_code == 200
    assert "Non verificabile" in r.text and 'aria-label="Nutri-Score B"' in r.text


def test_render_fonti_in_streaming_scarta_url_non_sicuri_ed_esegue_html_no(client):
    fonte = {"id": "lg-1", "documento": "<script>x</script>", "url": "javascript:alert(1)"}
    r = client.post("/render/fonti", json=[fonte])
    assert r.status_code == 200
    assert "<script>" not in r.text and "javascript:" not in r.text and "[lg-1]" in r.text


def test_render_con_corpo_non_valido_da_422(client):
    assert client.post("/render/fonti", json={"id": "x"}).status_code == 422
    assert client.post("/render/schede", json=["testo"]).status_code == 422


def test_render_elenco_vuoto_non_produce_html(client):
    assert client.post("/render/fonti", json=[]).text.strip() == ""
    assert client.post("/render/schede", json=[]).text.strip() == ""
