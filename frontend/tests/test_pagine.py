import json
import httpx

from tests.conftest import ALTRA_RIGA, ALTRO_ID, CONV_RIGA, ID, SCHEDA, messaggio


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
    assert '<div class="u" data-mid="m1">Ciao</div>' in r.text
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
    scheda = {**SCHEDA, "allergeni": [{"allergene": "soia", "esito": "boh"}]}
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[scheda])]))
    assert "Soia: Non verificabile" in client.get(f"/c/{ID}").text


def test_nutriscore_assente_non_inventato(client, be):
    scheda = {**SCHEDA, "nutriscore": None}
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(schede_prodotto=[scheda])]))
    r = client.get(f"/c/{ID}")
    assert "Nutri-Score non disponibile" in r.text and 'aria-label="Nutri-Score' not in r.text


def test_fonti_e_url_sicuri(client, be):
    fonti = [
        {"documento": "CREA", "direttiva": 6, "titolo_direttiva": "Zuccheri", "sezione": "Dolci", "pagina": 41, "url": "https://esempio.it/x"},
        {"documento": "Altro", "direttiva": 7, "titolo_direttiva": "Sale", "sezione": "x", "pagina": 12, "url": "javascript:alert(1)"},
    ]
    be.imposta("GET", f"/api/chat/{ID}", conversazione([messaggio(fonti=fonti)]))
    r = client.get(f"/c/{ID}")
    assert 'href="https://esempio.it/x"' in r.text and "p. 41" in r.text
    assert "Direttiva 6: Zuccheri" in r.text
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


def eventi(r):
    return json.loads(r.headers["HX-Trigger"])


VOCE_CESTINO = {"id": ALTRO_ID, "titolo": "Yogurt", "aggiornata_il": "2026-11-20T10:42:00+00:00",
                "eliminata_il": "2026-11-30T10:42:00+00:00", "scade_il": "2026-12-30T10:42:00+00:00"}


def test_elimina_conversazione_corrente_chiede_di_tornare_alla_home(client, be):
    be.imposta("DELETE", f"/api/chat/{ID}", None, stato=204)
    be.imposta("GET", "/api/chat/cestino", [VOCE_CESTINO])
    r = client.delete(f"/c/{ID}", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 200 and "HX-Redirect" not in r.headers
    assert eventi(r)["cestino"] == {"n": 1, "home": True}
    assert eventi(r)["toast"]["annulla"] == ID


def test_elimina_altra_conversazione_ridisegna_elenco_e_avvisa(client, be):
    be.imposta("DELETE", f"/api/chat/{ALTRO_ID}", None, stato=204)
    r = client.delete(f"/c/{ALTRO_ID}", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert f'data-id="{ID}" data-fissata="no" aria-current="true"' in r.text
    assert eventi(r)["cestino"]["home"] is False
    assert "cestino" in eventi(r)["toast"]["testo"] and eventi(r)["toast"]["annulla"] == ALTRO_ID


def test_ripristina_ridisegna_elenco_e_avvisa(client, be):
    be.imposta("POST", f"/api/chat/{ALTRO_ID}/ripristina", ALTRA_RIGA)
    r = client.post(f"/c/{ALTRO_ID}/ripristina", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 200 and "Yogurt" in r.text
    assert eventi(r)["toast"] == {"testo": "Conversazione ripristinata"}
    assert eventi(r)["cestino"] == {"n": 0}


def test_elimina_definitiva_avvisa_e_aggiorna_il_conteggio(client, be):
    be.imposta("DELETE", f"/api/chat/{ALTRO_ID}/definitiva", None, stato=204)
    r = client.delete(f"/c/{ALTRO_ID}/definitiva")
    assert r.status_code == 204
    assert eventi(r)["toast"] == {"testo": "Eliminata per sempre"} and eventi(r)["cestino"] == {"n": 0}


def test_ripristina_di_una_conversazione_scaduta_non_finge_successo(client, be):
    r = client.post(f"/c/{ALTRO_ID}/ripristina")
    assert r.status_code == 404 and "HX-Trigger" not in r.headers


def test_cestino_elenca_le_voci_con_giorni_rimasti(client, be):
    be.imposta("GET", "/api/chat/cestino", [VOCE_CESTINO])
    r = client.get("/cestino")
    assert r.status_code == 200 and "Yogurt" in r.text
    assert f'hx-post="/c/{ALTRO_ID}/ripristina"' in r.text and f'hx-delete="/c/{ALTRO_ID}/definitiva"' in r.text
    assert "restano" in r.text or "scade" in r.text


def test_cestino_vuoto(client, be):
    assert "Il cestino è vuoto." in client.get("/cestino").text


def test_la_pagina_mostra_quante_conversazioni_ci_sono_nel_cestino(client, be):
    be.imposta("GET", "/api/chat/cestino", [VOCE_CESTINO, {**VOCE_CESTINO, "id": ID}])
    r = client.get("/")
    assert 'id="n-cestino">2<' in r.text


def test_scadenza_in_giorni():
    from datetime import datetime, timezone
    from app.formati import scadenza
    ora = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    assert scadenza("2026-12-31T12:00:00+00:00", ora) == "restano 30 giorni"
    assert scadenza("2026-12-02T10:00:00+00:00", ora) == "scade domani"
    assert scadenza("2026-12-01T13:00:00+00:00", ora) == "scade domani"
    assert scadenza("2026-12-01T11:00:00+00:00", ora) == "scade oggi"


RIGA_FISSATA = {**ALTRA_RIGA, "fissata_il": "2026-11-30T09:00:00+00:00", "posizione_fissata": 0}


def test_elenco_separa_le_fissate_in_cima_con_la_puntina(client, be):
    be.imposta("GET", "/api/chat", [CONV_RIGA, RIGA_FISSATA])
    r = client.get("/sidebar")
    assert r.text.index("Fissate") < r.text.index("Yogurt") < r.text.index(">Conversazioni<") < r.text.index("Biscotti senza noci")
    assert f'data-id="{ALTRO_ID}" data-fissata="si"' in r.text and 'aria-label="Fissata"' in r.text


def test_elenco_senza_fissate_non_mostra_la_sezione(client, be):
    r = client.get("/sidebar")
    assert "Fissate" not in r.text and ">Conversazioni<" in r.text


def test_ogni_voce_ha_il_menu_azioni_e_niente_scorrimento(client, be):
    r = client.get("/sidebar")
    assert r.text.count('data-azione="menu-conv"') == 2
    assert 'class="del"' not in r.text and "mostra-elimina" not in r.text


def test_fissa_chiede_al_backend_e_avvisa(client, be):
    be.imposta("PATCH", f"/api/chat/{ALTRO_ID}", RIGA_FISSATA)
    r = client.post(f"/c/{ALTRO_ID}/fissa?fissata=true", headers={"HX-Current-URL": f"http://x/c/{ID}"})
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert "fissata" in eventi(r)["toast"]["testo"]
    assert ("PATCH", f"/api/chat/{ALTRO_ID}") in be.chiamate
    r = client.post(f"/c/{ALTRO_ID}/fissa?fissata=false")
    assert eventi(r)["toast"]["testo"] == "Rimossa dai fissati"


def test_rinomina_manda_il_titolo_ripulito(client, be, monkeypatch):
    inviati = []
    originale = be.__call__

    def spia(request):
        if request.method == "PATCH":
            inviati.append(request.content)
        return originale(request)

    be.imposta("PATCH", f"/api/chat/{ALTRO_ID}", {**ALTRA_RIGA, "titolo": "Nuovo"})
    monkeypatch.setattr(type(be), "__call__", lambda self, request: spia(request))
    r = client.post(f"/c/{ALTRO_ID}/rinomina", data={"titolo": "  Nuovo  "})
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert inviati == [b'{"titolo":"Nuovo"}']


def test_rinomina_con_titolo_vuoto_e_rifiutata_senza_toccare_il_backend(client, be):
    r = client.post(f"/c/{ALTRO_ID}/rinomina", data={"titolo": "   "})
    assert r.status_code == 422
    assert ("PATCH", f"/api/chat/{ALTRO_ID}") not in be.chiamate


def righe_fissate(n):
    return [{"id": f"{i:08d}-0000-0000-0000-000000000000", "titolo": f"Fissata {i}", "aggiornata_il": "2026-11-20T10:42:00+00:00",
             "fissata_il": "2026-11-30T09:00:00+00:00", "posizione_fissata": i} for i in range(1, n + 1)]


def test_le_fissate_seguono_la_posizione_e_mostrano_il_contatore(client, be):
    righe = righe_fissate(3)
    be.imposta("GET", "/api/chat", [righe[2], righe[0], righe[1], CONV_RIGA])
    r = client.get("/sidebar")
    assert r.text.index("Fissata 1") < r.text.index("Fissata 2") < r.text.index("Fissata 3")
    assert '<span class="cont">3/10</span>' in r.text
    assert 'data-pos="0" data-tot="3"' in r.text and 'data-pos="2" data-tot="3"' in r.text
    assert r.text.count('class="grip"') == 3


def test_limite_fissate_mostra_avviso_rosso_e_lascia_l_elenco_com_e(client, be):
    be.imposta("PATCH", f"/api/chat/{ID}", {"detail": "Puoi fissare al massimo 10 conversazioni"}, stato=409)
    r = client.post(f"/c/{ID}/fissa?fissata=true")
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert eventi(r)["toast"] == {"testo": "Puoi fissare al massimo 10 conversazioni", "errore": True}


def test_sposta_su_scambia_la_posizione_e_salva_l_ordine(client, be, monkeypatch):
    righe = righe_fissate(3)
    be.imposta("GET", "/api/chat", righe)
    be.imposta("PUT", "/api/chat/fissate/ordine", None, stato=204)
    inviati = []
    originale = type(be).__call__

    def spia(self, request):
        if request.method == "PUT":
            inviati.append(json.loads(request.content))
        return originale(self, request)

    monkeypatch.setattr(type(be), "__call__", spia)
    r = client.post(f"/c/{righe[2]['id']}/sposta?verso=su")
    assert r.status_code == 200
    assert inviati == [{"ids": [righe[0]["id"], righe[2]["id"], righe[1]["id"]]}]


def test_sposta_oltre_il_bordo_non_chiama_il_backend(client, be):
    righe = righe_fissate(2)
    be.imposta("GET", "/api/chat", righe)
    r = client.post(f"/c/{righe[0]['id']}/sposta?verso=su")
    assert r.status_code == 200 and ("PUT", "/api/chat/fissate/ordine") not in be.chiamate


def test_riordina_con_trascinamento_manda_gli_id_in_ordine(client, be, monkeypatch):
    righe = righe_fissate(2)
    be.imposta("GET", "/api/chat", righe)
    be.imposta("PUT", "/api/chat/fissate/ordine", None, stato=204)
    r = client.put("/c/fissate/ordine", data={"ids": f"{righe[1]['id']},{righe[0]['id']}"})
    assert r.status_code == 200 and ("PUT", "/api/chat/fissate/ordine") in be.chiamate


def test_riordina_rifiuta_id_non_validi(client, be):
    assert client.put("/c/fissate/ordine", data={"ids": "non-un-uuid"}).status_code == 422


def test_ripristino_singolo_avvisa_se_perde_la_fissata(client, be):
    fissata = {**VOCE_CESTINO, "fissata_il": "2026-11-30T09:00:00+00:00", "posizione_fissata": 0}
    be.imposta("GET", "/api/chat/cestino", [fissata])
    be.imposta("POST", f"/api/chat/{ALTRO_ID}/ripristina", {**ALTRA_RIGA, "fissata_il": None})
    r = client.post(f"/c/{ALTRO_ID}/ripristina")
    assert "già 10" in eventi(r)["toast"]["testo"]


def test_ripristina_tutte_in_un_colpo(client, be):
    be.imposta("POST", "/api/chat/cestino/ripristina", {"eseguite": 2})
    r = client.post("/cestino/ripristina", data={"ids": f"{ID},{ALTRO_ID}"})
    assert r.status_code == 200 and 'id="convs"' in r.text
    assert eventi(r)["toast"]["testo"] == "2 conversazioni ripristinate"


def test_elimina_molte_per_sempre(client, be):
    be.imposta("POST", "/api/chat/cestino/elimina", {"eseguite": 1})
    r = client.post("/cestino/elimina", data={"ids": ID})
    assert r.status_code == 204 and eventi(r)["toast"]["testo"] == "1 conversazione eliminata per sempre"


def test_azioni_di_gruppo_senza_id_sono_rifiutate(client, be):
    assert client.post("/cestino/elimina", data={"ids": ""}).status_code == 422
    assert client.post("/cestino/ripristina", data={"ids": " , "}).status_code == 422


def test_cestino_ha_barra_selezione_e_svuota(client, be):
    be.imposta("GET", "/api/chat/cestino", [VOCE_CESTINO])
    t = client.get("/cestino").text
    for azione in ("cest-seleziona", "cest-ripristina-tutte", "cest-svuota", "cest-ripristina-sel", "cest-elimina-sel", "cest-tutte"):
        assert f'data-azione="{azione}"' in t
    assert 'class="cest-check"' in t


def test_cestino_vuoto_non_mostra_la_barra(client, be):
    assert "cest-barra" not in client.get("/cestino").text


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
    fonte = {"documento": "<script>x</script>", "direttiva": 1, "titolo_direttiva": "t", "sezione": "s", "pagina": 2, "url": "javascript:alert(1)"}
    r = client.post("/render/fonti", json={"fonti": [fonte], "testo": "ok [Direttiva 1, p. 2]"})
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


def fonte(direttiva, pagina, documento):
    return {"documento": documento, "direttiva": direttiva, "titolo_direttiva": f"T{direttiva}", "sezione": "s", "pagina": pagina}


FONTI = [fonte(1, 10, "A"), fonte(2, 20, "B"), fonte(3, 30, "C")]


def test_citazioni_numerate_per_prima_comparsa_nel_testo():
    from app.formati import markdown
    html = str(markdown("Prima [Direttiva 2, p. 20], poi [Direttiva 1, p. 10], ancora [Direttiva 2, p. 20].", FONTI))
    assert html.count('class="cit"') == 3
    assert 'data-id="d2-p20" data-n="1"' in html and 'data-id="d1-p10" data-n="2"' in html
    assert html.index('data-n="1"') < html.index('data-n="2"') < html.rindex('data-n="1"')


def test_citazione_senza_fonte_resta_testo_e_non_inventa_note():
    from app.formati import markdown, note
    testo = "Dato [Direttiva 9, p. 99] e [Direttiva 1, p. 10]."
    html = str(markdown(testo, FONTI))
    assert "[Direttiva 9, p. 99]" in html and html.count('class="cit"') == 1
    assert [r["id"] for r in note(FONTI, testo)][0] == "d1-p10"


def test_citazioni_dentro_codice_non_diventano_numeri():
    from app.formati import markdown
    html = str(markdown("Scrivi `[Direttiva 1, p. 10]` ma anche [Direttiva 2, p. 20].", FONTI))
    assert "<code>[Direttiva 1, p. 10]</code>" in html and html.count('class="cit"') == 1


def test_note_ordinate_come_le_citazioni_poi_le_non_citate():
    from app.formati import note
    righe = note(FONTI, "Vale [Direttiva 3, p. 30] e [Direttiva 1, p. 10].")
    assert [(r["n"], r["id"], r["citata"]) for r in righe] == [(1, "d3-p30", True), (2, "d1-p10", True), (3, "d2-p20", False)]


def test_citazioni_senza_fonti_non_cambiano_il_testo():
    from app.formati import markdown
    assert "[Direttiva 1, p. 10]" in str(markdown("Vedi [Direttiva 1, p. 10].", []))
    assert "[Direttiva 1, p. 10]" in str(markdown("Vedi [Direttiva 1, p. 10]."))


def test_nome_allergene_leggibile():
    from app.formati import nome_allergene
    assert nome_allergene("frutta_a_guscio") == "frutta a guscio"
    assert nome_allergene("altro:kiwi") == "kiwi"


def scheda_con(*coppie):
    return {"allergeni": [{"allergene": n, "esito": e} for n, e in coppie]}


def test_verdetto_assente_senza_allergeni_dichiarati():
    from app.formati import verdetto
    assert verdetto(scheda_con(("glutine", "presente")), []) is None
    assert verdetto(scheda_con(("glutine", "presente")), None) is None


def test_verdetto_rosso_se_contiene_un_allergene_dichiarato():
    from app.formati import verdetto
    v = verdetto(scheda_con(("glutine", "presente"), ("latte", "assente")), ["Glutine", "latte"])
    assert v["classe"] == "presente" and v["titolo"] == "Da evitare" and "glutine" in v["dettaglio"]


def test_verdetto_elenca_piu_allergeni_presenti():
    from app.formati import verdetto
    v = verdetto(scheda_con(("glutine", "presente"), ("latte", "presente")), ["glutine", "latte"])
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


def risultato(titolo, testo, eliminata_il=None, nel_titolo=False, mid="m9"):
    return {"id": ID, "titolo": titolo, "aggiornata_il": "2026-11-24T10:42:00+00:00", "fissata_il": None,
            "posizione_fissata": None, "eliminata_il": eliminata_il, "nel_titolo": nel_titolo,
            "corrispondenze": [{"id": mid, "ruolo": "utente", "contenuto": testo}] if testo else []}


def test_cerca_evidenzia_senza_badare_ad_accenti_e_maiuscole(client, be):
    be.imposta("GET", "/api/chat/cerca", [risultato("Più zucchero?", "Quanto ZUCCHERO al giorno, più o meno?", nel_titolo=True)])
    r = client.get("/cerca", params={"q": "piu"})
    assert r.status_code == 200
    assert "<mark>Più</mark>" in r.text
    assert 'data-mid="m9"' in r.text and f'data-id="{ID}"' in r.text


def test_cerca_non_esegue_html_dei_messaggi(client, be):
    be.imposta("GET", "/api/chat/cerca", [risultato("x", "prova <script>alert(1)</script> ok")])
    r = client.get("/cerca", params={"q": "prova"})
    assert "<script>alert" not in r.text and "&lt;script&gt;" in r.text


def test_cerca_segna_il_cestino_e_offre_ripristina(client, be):
    be.imposta("GET", "/api/chat/cerca", [risultato("Olio", "olio extravergine", eliminata_il="2026-11-20T10:00:00+00:00")])
    r = client.get("/cerca", params={"q": "olio"})
    assert "Nel cestino" in r.text and 'data-cestino="si"' in r.text and "ripristina-ricerca" in r.text


def test_cerca_senza_risultati_lo_dice_e_con_meno_di_due_lettere_non_chiama_il_backend(client, be):
    be.imposta("GET", "/api/chat/cerca", [])
    assert "non ha trovato nulla" in client.get("/cerca", params={"q": "zzz"}).text
    be.chiamate.clear()
    assert client.get("/cerca", params={"q": "a"}).status_code == 204
    assert be.chiamate == []


def test_cerca_con_backend_giu_da_errore_visibile(client, be):
    be.imposta("GET", "/api/chat/cerca", {"detail": "boom"}, stato=500)
    assert client.get("/cerca", params={"q": "olio"}, headers={"HX-Request": "true"}).status_code == 503


def test_home_non_mostra_la_striscia_gnam_ricorda(client, be):
    r = client.get("/")
    assert 'id="ricorda-box"' in r.text and "Gnam ricorda:" not in r.text


def test_conversazione_mostra_gli_allergeni_ricordati_con_il_piu(client, be):
    be.imposta("GET", f"/api/chat/{ID}", {**CONV_RIGA, "messaggi": [messaggio("utente", "ciao")], "allergeni_utente": ["frutta_a_guscio", "altro:kiwi"]})
    r = client.get(f"/c/{ID}")
    assert "Gnam ricorda:" in r.text
    assert 'data-k="frutta_a_guscio"' in r.text and "frutta a guscio" in r.text
    assert "kiwi" in r.text and 'id="piu-allergene"' in r.text


def test_conversazione_con_messaggi_senza_allergeni_ha_comunque_il_piu(client, be):
    be.imposta("GET", f"/api/chat/{ID}", {**CONV_RIGA, "messaggi": [messaggio("utente", "ciao")], "allergeni_utente": []})
    r = client.get(f"/c/{ID}")
    assert "Gnam ricorda:" in r.text and 'id="piu-allergene"' in r.text and 'class="rchip"' not in r.text


def test_imposta_allergeni_salva_nel_backend_e_rende_i_chip(client, be):
    be.imposta("PUT", f"/api/chat/{ID}/allergeni", {"allergeni": ["latte", "uova"]})
    r = client.put(f"/c/{ID}/allergeni", json={"allergeni": ["latte", "uova"]})
    assert r.status_code == 200
    assert ("PUT", f"/api/chat/{ID}/allergeni") in be.chiamate
    assert 'data-k="latte"' in r.text and 'data-k="uova"' in r.text


def test_imposta_allergeni_rifiuta_nomi_sconosciuti_senza_toccare_il_backend(client, be):
    r = client.put(f"/c/{ID}/allergeni", json={"allergeni": ["<script>"]})
    assert r.status_code == 422
    assert ("PUT", f"/api/chat/{ID}/allergeni") not in be.chiamate
    assert client.put(f"/c/{ID}/allergeni", json={"allergeni": "latte"}).status_code == 422


def test_render_ricorda_non_esegue_html(client, be):
    r = client.post("/render/ricorda", json={"allergeni_utente": ["altro:<b>x</b>"]})
    assert r.status_code == 200 and "<b>x</b>" not in r.text and "&lt;b&gt;" in r.text
    assert client.post("/render/ricorda", json={"allergeni_utente": [3]}).status_code == 422
