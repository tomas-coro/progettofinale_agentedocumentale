(function () {
  const app = document.getElementById("app");
  if (!app) return;
  const msgs = document.getElementById("msgs");
  const form = document.getElementById("comp");
  const campo = document.getElementById("testo");
  const bottone = document.getElementById("invia");
  const mobile = matchMedia("(max-width: 760px)");

  const ICONE = {
    ok: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
    avviso: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l10 18H2zM12 10v5M12 18v.5"/></svg>',
  };
  const ETICHETTE_STRUMENTI = {
    cerca_linee_guida: "Consulto le linee guida CREA",
    cerca_prodotto: "Cerco i prodotti nel catalogo",
    verifica_allergeni: "Verifico gli allergeni",
    confronta_prodotti: "Confronto i prodotti",
  };

  let inCorso = false;
  let inVolo = null;

  /* tema */
  const tema = document.getElementById("tema");
  const html = document.documentElement;
  function aggiornaTema() {
    const scuro = html.dataset.theme === "dark";
    tema.innerHTML = scuro
      ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
      : '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 14.5A8 8 0 0 1 9.5 4 8 8 0 1 0 20 14.5z"/></svg>';
    tema.setAttribute("aria-label", scuro ? "Passa al tema chiaro" : "Passa al tema scuro");
  }
  tema.addEventListener("click", () => {
    html.dataset.theme = html.dataset.theme === "dark" ? "light" : "dark";
    try { localStorage.setItem("tema", html.dataset.theme); } catch (e) {}
    aggiornaTema();
  });
  aggiornaTema();

  /* menu a cassetto (mobile) */
  const menu = document.getElementById("menu");
  function apriMenu(aperto) {
    if (!aperto) chiudiMenuConv(false);
    app.dataset.drawer = aperto ? "open" : "closed";
    if (mobile.matches) menu.inert = !aperto;
  }
  function sincronizzaMenu() { menu.inert = mobile.matches && app.dataset.drawer !== "open"; }
  sincronizzaMenu();
  mobile.addEventListener("change", sincronizzaMenu);
  document.getElementById("apri-menu").addEventListener("click", () => apriMenu(true));
  document.getElementById("scrim").addEventListener("click", () => apriMenu(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") apriMenu(false); });

  let tocco = null;
  document.addEventListener("touchstart", (e) => {
    const t = e.touches[0];
    const apertoOra = app.dataset.drawer === "open";
    tocco = mobile.matches && (apertoOra || t.clientX < 24) ? { x: t.clientX, y: t.clientY, aperto: apertoOra } : null;
  }, { passive: true });
  document.addEventListener("touchend", (e) => {
    if (!tocco) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - tocco.x, dy = Math.abs(t.clientY - tocco.y);
    if (dy < 60 && !tocco.aperto && dx > 60) apriMenu(true);
    if (dy < 60 && tocco.aperto && dx < -60) apriMenu(false);
    tocco = null;
  }, { passive: true });

  /* avvisi e cestino */
  const zonaToast = document.getElementById("toast");
  const contatore = document.getElementById("n-cestino");
  const apriCestino = document.getElementById("apri-cestino");
  const DURATA_TOAST = 8000;
  let timerToast = null, finePrevista = 0, restante = 0;

  function nascondiToast() { clearTimeout(timerToast); zonaToast.classList.remove("on"); }
  function avviaTimerToast(ms) {
    clearTimeout(timerToast);
    finePrevista = Date.now() + ms;
    timerToast = setTimeout(nascondiToast, ms);
  }
  function pausaToast() {
    if (!zonaToast.classList.contains("on")) return;
    restante = Math.max(1500, finePrevista - Date.now());
    clearTimeout(timerToast);
  }
  function riprendiToast() { if (zonaToast.classList.contains("on")) avviaTimerToast(restante); }
  zonaToast.addEventListener("mouseenter", pausaToast);
  zonaToast.addEventListener("focusin", pausaToast);
  zonaToast.addEventListener("mouseleave", riprendiToast);
  zonaToast.addEventListener("focusout", riprendiToast);

  function mostraToast({ testo, annulla, errore }) {
    zonaToast.replaceChildren();
    zonaToast.classList.toggle("err", Boolean(errore));
    const t = document.createElement("span");
    t.textContent = testo;
    zonaToast.append(t);
    if (annulla) {
      const b = document.createElement("button");
      b.type = "button";
      b.textContent = "Annulla";
      b.addEventListener("click", () => {
        nascondiToast();
        htmx.ajax("POST", `/c/${annulla}/ripristina`, { target: "#convs", swap: "outerHTML" });
      });
      zonaToast.append(b);
    }
    const chiudi = document.createElement("button");
    chiudi.type = "button";
    chiudi.className = "chiudi";
    chiudi.setAttribute("aria-label", "Chiudi avviso");
    chiudi.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
    chiudi.addEventListener("click", nascondiToast);
    zonaToast.append(chiudi);
    const barra = document.createElement("i");
    barra.className = "barra";
    barra.setAttribute("aria-hidden", "true");
    barra.style.setProperty("--durata", DURATA_TOAST + "ms");
    zonaToast.append(barra);
    zonaToast.classList.add("on");
    avviaTimerToast(DURATA_TOAST);
  }

  let trascinaToast = null;
  zonaToast.addEventListener("pointerdown", (e) => {
    if (e.target.closest("button") || !zonaToast.classList.contains("on")) return;
    trascinaToast = { x: e.clientX, y: e.clientY, dx: 0, dy: 0 };
    zonaToast.setPointerCapture(e.pointerId);
    zonaToast.classList.add("drag");
    pausaToast();
  });
  zonaToast.addEventListener("pointermove", (e) => {
    if (!trascinaToast) return;
    trascinaToast.dx = e.clientX - trascinaToast.x;
    trascinaToast.dy = Math.max(-12, e.clientY - trascinaToast.y);
    zonaToast.style.transform = `translate(calc(-50% + ${trascinaToast.dx}px), ${trascinaToast.dy}px)`;
    zonaToast.style.opacity = String(Math.max(0.25, 1 - Math.max(Math.abs(trascinaToast.dx) / 220, trascinaToast.dy / 120)));
  });
  function fineTrascinaToast() {
    if (!trascinaToast) return;
    const { dx, dy } = trascinaToast;
    trascinaToast = null;
    zonaToast.classList.remove("drag");
    if (Math.abs(dx) > 70 || dy > 40) {
      clearTimeout(timerToast);
      zonaToast.style.transform = `translate(calc(-50% + ${dx * 3}px), ${Math.max(dy, 0) * 3}px)`;
      zonaToast.style.opacity = "0";
      setTimeout(() => { zonaToast.classList.remove("on"); zonaToast.style.transform = ""; zonaToast.style.opacity = ""; }, 220);
    } else {
      zonaToast.style.transform = "";
      zonaToast.style.opacity = "";
      riprendiToast();
    }
  }
  zonaToast.addEventListener("pointerup", fineTrascinaToast);
  zonaToast.addEventListener("pointercancel", fineTrascinaToast);

  function cestinoAperto() { return menu.dataset.vista === "cestino"; }
  function caricaCestino() {
    delete document.getElementById("cestino-lista").dataset.selezione;
    return htmx.ajax("GET", "/cestino", { target: "#cestino-lista", swap: "innerHTML" });
  }
  function mostraCestino(si) {
    if (si) {
      menu.dataset.vista = "cestino";
      caricaCestino();
      document.getElementById("chiudi-cestino").focus();
    } else {
      delete menu.dataset.vista;
      apriCestino.focus();
    }
  }
  apriCestino.addEventListener("click", () => mostraCestino(true));
  document.getElementById("chiudi-cestino").addEventListener("click", () => mostraCestino(false));

  document.addEventListener("toast", (e) => mostraToast(e.detail));
  document.addEventListener("cestino", (e) => {
    contatore.textContent = e.detail.n;
    apriCestino.setAttribute("aria-label", `Apri il cestino, ${e.detail.n} conversazioni`);
    if (cestinoAperto()) caricaCestino();
    if (e.detail.home) vai("/", true);
  });
  document.addEventListener("click", (e) => {
    const bt = e.target.closest('[data-azione="chiedi-definitiva"], [data-azione="annulla-definitiva"]');
    if (!bt) return;
    const voce = bt.closest(".cest-voce");
    const chiedi = bt.dataset.azione === "chiedi-definitiva";
    voce.querySelector(".cest-azioni").hidden = chiedi;
    voce.querySelector(".cest-conferma").hidden = !chiedi;
    voce.classList.toggle("chiede", chiedi);
    voce.querySelector(chiedi ? '[data-azione="annulla-definitiva"]' : '[data-azione="chiedi-definitiva"]').focus();
  });

  const listaCestino = document.getElementById("cestino-lista");
  let azionePendente = null;
  const idCestino = () => [...listaCestino.querySelectorAll(".cest-voce")].map((v) => v.dataset.id);
  const idSelezionati = () => [...listaCestino.querySelectorAll(".cest-check:checked")].map((c) => c.closest(".cest-voce").dataset.id);
  const plurale = (n, uno, molti) => `${n} ${n === 1 ? uno : molti}`;
  function aggiornaSelezione() {
    const n = idSelezionati().length;
    listaCestino.querySelector(".cest-sel-n").textContent = plurale(n, "selezionata", "selezionate");
    listaCestino.querySelectorAll('[data-azione="cest-ripristina-sel"], [data-azione="cest-elimina-sel"]').forEach((b) => { b.disabled = n === 0; });
  }
  function modoSelezione(si) {
    if (si) listaCestino.dataset.selezione = "si"; else delete listaCestino.dataset.selezione;
    listaCestino.querySelector('[data-azione="cest-seleziona"]').setAttribute("aria-pressed", String(si));
    listaCestino.querySelector(".cest-sel-barra").hidden = !si;
    listaCestino.querySelectorAll(".cest-check").forEach((c) => { c.checked = false; });
    aggiornaSelezione();
  }
  function chiediMassa(testo, tipo, ids) {
    azionePendente = { tipo, ids };
    const riquadro = listaCestino.querySelector(".cest-conf-massa");
    riquadro.querySelector(".cest-conf-testo").textContent = testo;
    riquadro.hidden = false;
    riquadro.querySelector('[data-azione="cest-no"]').focus();
  }
  function eseguiMassa(tipo, ids) {
    const valori = { ids: ids.join(",") };
    if (tipo === "ripristina") htmx.ajax("POST", "/cestino/ripristina", { target: "#convs", swap: "outerHTML", values: valori });
    else htmx.ajax("POST", "/cestino/elimina", { target: "#cestino-lista", swap: "none", values: valori });
  }
  listaCestino.addEventListener("change", (e) => { if (e.target.matches(".cest-check")) aggiornaSelezione(); });
  listaCestino.addEventListener("click", (e) => {
    const bt = e.target.closest('[data-azione^="cest-"]');
    if (!bt) return;
    const azione = bt.dataset.azione;
    const tutte = idCestino();
    if (azione === "cest-seleziona") modoSelezione(listaCestino.dataset.selezione !== "si");
    else if (azione === "cest-tutte") {
      const spunte = [...listaCestino.querySelectorAll(".cest-check")];
      const tutteSpuntate = spunte.every((c) => c.checked);
      spunte.forEach((c) => { c.checked = !tutteSpuntate; });
      aggiornaSelezione();
    }
    else if (azione === "cest-ripristina-tutte") eseguiMassa("ripristina", tutte);
    else if (azione === "cest-ripristina-sel") eseguiMassa("ripristina", idSelezionati());
    else if (azione === "cest-svuota") chiediMassa(`Svuotare il cestino? ${plurale(tutte.length, "conversazione sparisce", "conversazioni spariscono")} per sempre.`, "elimina", tutte);
    else if (azione === "cest-elimina-sel") {
      const ids = idSelezionati();
      chiediMassa(`Eliminare per sempre ${plurale(ids.length, "conversazione", "conversazioni")}? Non si recupera.`, "elimina", ids);
    }
    else if (azione === "cest-no") { azionePendente = null; listaCestino.querySelector(".cest-conf-massa").hidden = true; }
    else if (azione === "cest-si" && azionePendente) { const { tipo, ids } = azionePendente; azionePendente = null; eseguiMassa(tipo, ids); }
  });

  const PERCORSI_AVVISATI = /^\/(c\/|cestino)/;
  function richiestaFallita(e) {
    const percorso = e.detail.pathInfo?.requestPath || e.detail.requestConfig?.path || "";
    if (PERCORSI_AVVISATI.test(percorso)) mostraToast({ testo: "Non sono riuscito a completare l'operazione. Riprova.", errore: true });
  }
  document.addEventListener("htmx:responseError", richiestaFallita);
  document.addEventListener("htmx:sendError", richiestaFallita);

  /* menu delle conversazioni */
  const menuCv = document.getElementById("menu-cv");
  let menuDi = null;

  function chiudiMenuConv(rimettiFuoco) {
    if (!menuDi) return;
    menuDi.bottone.setAttribute("aria-expanded", "false");
    menuCv.hidden = true;
    if (rimettiFuoco) menuDi.bottone.focus();
    menuDi = null;
  }
  function apriMenuConv(bottone) {
    chiudiMenuConv(false);
    const cv = bottone.closest(".cv");
    const fissata = cv.dataset.fissata === "si";
    menuDi = { id: cv.dataset.id, fissata, bottone, cv };
    bottone.setAttribute("aria-expanded", "true");
    menuCv.querySelector('[data-voce="fissa"] .et').textContent = fissata ? "Rimuovi dai fissati" : "Fissa";
    menuCv.querySelector('[data-ico="fissa"]').hidden = fissata;
    menuCv.querySelector('[data-ico="togli"]').hidden = !fissata;
    const pos = Number(cv.dataset.pos), tot = Number(cv.dataset.tot);
    const su = menuCv.querySelector('[data-voce="su"]'), giu = menuCv.querySelector('[data-voce="giu"]');
    su.hidden = giu.hidden = !fissata;
    su.disabled = !fissata || pos <= 0;
    giu.disabled = !fissata || pos >= tot - 1;
    menuCv.hidden = false;
    const r = bottone.getBoundingClientRect();
    const larghezza = menuCv.offsetWidth, altezza = menuCv.offsetHeight;
    const x = Math.max(8, Math.min(r.right - larghezza, innerWidth - larghezza - 8));
    const sotto = r.bottom + 4;
    const y = sotto + altezza > innerHeight - 8 ? Math.max(8, r.top - altezza - 4) : sotto;
    menuCv.style.left = x + "px";
    menuCv.style.top = y + "px";
    menuCv.querySelector("button").focus();
  }
  function eseguiVoce(voce) {
    if (!menuDi) return;
    const { id, fissata, cv } = menuDi;
    chiudiMenuConv(false);
    if (voce === "fissa") {
      htmx.ajax("POST", `/c/${id}/fissa?fissata=${!fissata}`, { target: "#convs", swap: "outerHTML" });
    } else if (voce === "su" || voce === "giu") {
      htmx.ajax("POST", `/c/${id}/sposta?verso=${voce}`, { target: "#convs", swap: "outerHTML" });
    } else if (voce === "elimina") {
      htmx.ajax("DELETE", `/c/${id}`, { target: "#convs", swap: "outerHTML" });
    } else if (voce === "rinomina") {
      rinominaInline(cv);
    }
  }
  function rinominaInline(cv) {
    const riga = cv.querySelector(".row"), tx = riga.querySelector(".tx");
    const vecchio = tx.querySelector(".t").textContent.trim();
    const campo = document.createElement("input");
    campo.className = "rinomina";
    campo.type = "text";
    campo.maxLength = 120;
    campo.value = vecchio;
    campo.setAttribute("aria-label", "Nuovo titolo della conversazione");
    tx.hidden = true;
    riga.insertBefore(campo, tx);
    campo.focus();
    campo.select();
    let finito = false;
    const chiudi = () => { campo.remove(); tx.hidden = false; };
    const salva = () => {
      if (finito) return;
      finito = true;
      const nuovo = campo.value.trim();
      if (!nuovo || nuovo === vecchio) { chiudi(); return; }
      htmx.ajax("POST", `/c/${cv.dataset.id}/rinomina`, { target: "#convs", swap: "outerHTML", values: { titolo: nuovo } })
        .then(sincronizzaTitolo, chiudi);
    };
    campo.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); salva(); }
      else if (e.key === "Escape") { e.stopPropagation(); finito = true; chiudi(); }
    });
    campo.addEventListener("blur", salva);
  }
  document.addEventListener("click", (e) => {
    const apri = e.target.closest('[data-azione="menu-conv"]');
    if (apri) {
      if (menuDi && menuDi.bottone === apri) chiudiMenuConv(false);
      else apriMenuConv(apri);
      return;
    }
    const voce = e.target.closest("#menu-cv [data-voce]");
    if (voce) { eseguiVoce(voce.dataset.voce); return; }
    chiudiMenuConv(false);
  });
  document.addEventListener("keydown", (e) => {
    if (menuDi) {
      const tasti = { p: "fissa", r: "rinomina", Delete: "elimina", Backspace: "elimina" };
      const voce = tasti[e.key] || tasti[e.key.toLowerCase?.()];
      if (e.key === "Escape") { e.stopImmediatePropagation(); e.preventDefault(); chiudiMenuConv(true); }
      else if (voce && !e.metaKey && !e.ctrlKey && !e.altKey) { e.preventDefault(); eseguiVoce(voce); }
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const voci = [...menuCv.querySelectorAll("button:not([hidden]):not(:disabled)")];
        const ora = voci.indexOf(document.activeElement);
        voci[(ora + (e.key === "ArrowDown" ? 1 : -1) + voci.length) % voci.length].focus();
      } else if (e.key === "Tab") chiudiMenuConv(false);
    } else if (e.key === "Escape" && zonaToast.classList.contains("on")) {
      nascondiToast();
    }
  }, true);
  let trascinato = null, ordinePrima = "";
  const idFissate = () => [...document.querySelectorAll('#convs .cv[data-fissata="si"]')].map((x) => x.dataset.id).join(",");
  document.addEventListener("mousedown", (e) => {
    const g = e.target.closest?.(".grip");
    if (g) g.closest(".cv").draggable = true;
  });
  document.addEventListener("dragstart", (e) => {
    const cv = e.target.closest?.('.cv[data-fissata="si"]');
    if (!cv || !cv.draggable) return;
    chiudiMenuConv(false);
    trascinato = cv;
    ordinePrima = idFissate();
    cv.classList.add("sposta");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", cv.dataset.id);
  });
  document.addEventListener("dragover", (e) => {
    if (!trascinato) return;
    const su = e.target.closest?.('.cv[data-fissata="si"]');
    if (!su || su === trascinato) return;
    e.preventDefault();
    const r = su.getBoundingClientRect();
    su.parentNode.insertBefore(trascinato, e.clientY > r.top + r.height / 2 ? su.nextSibling : su);
  });
  document.addEventListener("drop", (e) => { if (trascinato) e.preventDefault(); });
  document.addEventListener("dragend", () => {
    if (!trascinato) return;
    const cv = trascinato;
    trascinato = null;
    cv.classList.remove("sposta");
    cv.draggable = false;
    const ids = idFissate();
    if (ids !== ordinePrima) htmx.ajax("PUT", "/c/fissate/ordine", { target: "#convs", swap: "outerHTML", values: { ids } });
  });
  document.getElementById("convs").parentElement.addEventListener("scroll", () => chiudiMenuConv(false), true);

  /* campo di scrittura */
  function adattaCampo() {
    campo.style.height = "auto";
    campo.style.height = Math.min(campo.scrollHeight, 140) + "px";
  }
  campo.addEventListener("input", adattaCampo);
  campo.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const testo = campo.value.trim();
    if (testo && !inCorso) invia(testo);
  });
  document.addEventListener("click", (e) => {
    const es = e.target.closest(".esempio");
    if (es && !inCorso) invia(es.dataset.testo);
  });

  /* scorrimento */
  function inFondo() { return msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight < 80; }
  function vaiInFondo(forza) { if (forza || inFondo()) msgs.scrollTop = msgs.scrollHeight; }
  msgs.style.scrollBehavior = "auto";
  vaiInFondo(true);
  requestAnimationFrame(() => { msgs.style.scrollBehavior = ""; });

  function nodo(htmlTesto) {
    const t = document.createElement("template");
    t.innerHTML = htmlTesto.trim();
    return t.content.firstElementChild;
  }
  function mascotte(stato, classe) {
    const n = document.getElementById("tpl-mascotte").content.firstElementChild.cloneNode(true);
    n.dataset.state = stato;
    if (classe) n.classList.add(classe);
    return n.outerHTML;
  }
  function esc(s) { const d = document.createElement("div"); d.textContent = s; return d.innerHTML; }

  async function assicuraConversazione() {
    if (app.dataset.conv) return app.dataset.conv;
    const r = await fetch("/c", { method: "POST" });
    if (!r.ok) throw new Error("Non riesco a creare la conversazione.");
    const { id } = await r.json();
    app.dataset.conv = id;
    history.replaceState(null, "", `/c/${id}`);
    return id;
  }

  function blocchi(buffer) {
    const pezzi = buffer.split("\n\n");
    return { completi: pezzi.slice(0, -1), resto: pezzi[pezzi.length - 1] };
  }
  function leggiEvento(blocco) {
    let nome = "message", dati = [];
    for (const riga of blocco.split("\n")) {
      if (riga.startsWith("event:")) nome = riga.slice(6).trim();
      else if (riga.startsWith("data:")) dati.push(riga.slice(5).trim());
    }
    if (!dati.length) return null;
    try { return { nome, dati: JSON.parse(dati.join("\n")) }; } catch (e) { return null; }
  }

  const md = window.markdownit({ html: false });
  const FORMA_CITAZIONE = "\\[Direttiva (\\d+), p\\. (\\d+)\\]";
  const idFonte = (f) => `d${f.direttiva}-p${f.pagina}`;

  function bottoneCitazione(id, n) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "cit";
    b.dataset.id = id;
    b.dataset.n = String(n);
    b.setAttribute("aria-label", `Vai alla nota ${n}`);
    b.textContent = String(n);
    return b;
  }
  function numeraCitazioni(radice, validi) {
    const ordine = [];
    const giro = document.createTreeWalker(radice, NodeFilter.SHOW_TEXT, {
      acceptNode: (n) => (n.parentElement.closest("code, pre") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
    });
    const nodi = [];
    while (giro.nextNode()) nodi.push(giro.currentNode);
    nodi.forEach((n) => {
      const testo = n.nodeValue;
      const re = new RegExp(FORMA_CITAZIONE, "g");
      const frammento = document.createDocumentFragment();
      let ultimo = 0, trovata = false, m;
      while ((m = re.exec(testo))) {
        const id = `d${m[1]}-p${m[2]}`;
        if (validi && !validi.has(id)) continue;
        if (!ordine.includes(id)) ordine.push(id);
        frammento.append(testo.slice(ultimo, m.index), bottoneCitazione(id, ordine.indexOf(id) + 1));
        ultimo = m.index + m[0].length;
        trovata = true;
      }
      if (!trovata) return;
      frammento.append(testo.slice(ultimo));
      n.replaceWith(frammento);
    });
  }
  const riduciMovimento = matchMedia("(prefers-reduced-motion: reduce)");

  const CARATTERI_AL_SECONDO = 75;

  function creaScrittore(el) {
    let coda = "", mostrato = "", attivo = false, inAttesa = [], ultimo = 0, resto = 0;
    function disegna() {
      el.innerHTML = md.render(mostrato);
      numeraCitazioni(el, null);
      let fondo = el;
      while (fondo.lastElementChild && !["TABLE", "PRE"].includes(fondo.lastElementChild.tagName)) fondo = fondo.lastElementChild;
      const cursore = document.createElement("span");
      cursore.className = "cursore";
      cursore.setAttribute("aria-hidden", "true");
      fondo.append(cursore);
    }
    function passo(ora) {
      if (!coda) {
        attivo = false;
        inAttesa.splice(0).forEach((risolvi) => risolvi());
        return;
      }
      const dt = Math.min(64, ora - ultimo);
      ultimo = ora;
      resto += (CARATTERI_AL_SECONDO + coda.length * 0.6) * dt / 1000;
      const n = riduciMovimento.matches ? coda.length : Math.floor(resto);
      if (n > 0) {
        resto -= n;
        mostrato += coda.slice(0, n);
        coda = coda.slice(n);
        disegna();
        if (el.isConnected) vaiInFondo(false);
      }
      requestAnimationFrame(passo);
    }
    return {
      aggiungi(testo) {
        coda += testo;
        if (!attivo) { attivo = true; ultimo = performance.now(); resto = 0; requestAnimationFrame(passo); }
      },
      svuotato() {
        return !coda && !attivo ? Promise.resolve() : new Promise((risolvi) => inAttesa.push(risolvi));
      },
      rifinisci(validi) {
        el.innerHTML = md.render(mostrato);
        numeraCitazioni(el, validi);
      },
    };
  }


  function contaSu(el, ritardo) {
    const finale = el.textContent.trim();
    const m = finale.match(/^(\d+(?:[.,]\d{1,2})?)(.*)$/s);
    if (!m) return;
    const virgola = m[1].includes(",");
    const numero = parseFloat(m[1].replace(",", "."));
    const decimali = (m[1].split(/[.,]/)[1] || "").length;
    const scrivi = (v) => {
      const t = v.toFixed(decimali);
      el.textContent = (virgola ? t.replace(".", ",") : t) + m[2];
    };
    scrivi(0);
    setTimeout(() => {
      const inizio = performance.now();
      const giro = (ora) => {
        const k = Math.min(1, (ora - inizio) / 520);
        if (k >= 1) { el.textContent = finale; return; }
        scrivi(numero * (1 - Math.pow(1 - k, 3)));
        requestAnimationFrame(giro);
      };
      requestAnimationFrame(giro);
    }, ritardo);
  }

  function preparaPezzi(dove, selettori, conteggio) {
    const pezzi = [...dove.querySelectorAll(selettori)];
    const passo = Math.min(110, Math.round(900 / Math.max(1, pezzi.length)));
    dove.style.setProperty("--passo", passo + "ms");
    pezzi.forEach((p, i) => {
      p.style.setProperty("--i", i);
      p.classList.add("pz");
      if (conteggio && p.matches(".valori > div")) contaSu(p.querySelector("dd"), i * passo);
    });
    return pezzi.length * passo + 700;
  }

  const PEZZI_SCHEDE = ".stamp, .scheda header > div, .scheda .ns, .scheda .ns-nd, .per100, .valori > div, .allergeni li";
  const PEZZI_FONTI = ".fonti .lbl, .note li";

  async function rendi(percorso, dati) {
    const r = await fetch(percorso, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dati) });
    if (!r.ok) throw new Error(`Rendering ${percorso} fallito (${r.status}).`);
    return r.text();
  }

  async function invia(testo) {
    inCorso = true;
    bottone.disabled = true;
    const partenza = campo.getBoundingClientRect();
    campo.value = "";
    adattaCampo();
    const vuoto = document.getElementById("vuoto");
    if (vuoto) vuoto.remove();

    const utente = nodo('<div class="u fermo"></div>');
    utente.textContent = testo;
    msgs.appendChild(utente);

    const attesa = nodo(
      '<article class="a pending" aria-busy="true">' + mascotte("chew", "sm") +
      '<div class="ans"><div class="att"><span>Gnam sta cercando la risposta</span></div><div class="sk" aria-hidden="true"><i></i><i></i><i></i></div>' +
      '<div class="steps" role="status" aria-live="polite"></div>' +
      '<div class="bgrid"><aside class="margine extra-schede" aria-label="Prodotti"></aside>' +
      '<div class="col-testo"><div class="testo" hidden></div><div class="extra-fonti"></div></div></div></div></article>'
    );
    msgs.appendChild(attesa);
    vaiInFondo(true);
    nasceDalCampo(utente, partenza);

    const sk = attesa.querySelector(".sk"), passi = attesa.querySelector(".steps"), att = attesa.querySelector(".att");
    const live = attesa.querySelector(".testo");
    const slot = { schede: attesa.querySelector(".extra-schede"), fonti: attesa.querySelector(".extra-fonti") };
    const scrittore = creaScrittore(live);
    let errore = null, concluso = false, dopoIlTesto = Promise.resolve(), mia = null;
    let testoTotale = "", schedeRicevute = null, fontiRicevute = null, idFonti = new Set();

    async function compari(percorso, dati, dove, selettori, prima) {
      const html = await rendi(percorso, dati);
      const t = document.createElement("template");
      t.innerHTML = html.trim();
      dove.append(t.content);
      const durata = preparaPezzi(dove, selettori, percorso === "/render/schede");
      if (prima) prima();
      if (dove.isConnected) vaiInFondo(false);
      if (!riduciMovimento.matches) await pausa(durata);
    }

    function componiFinale(dati) {
      dopoIlTesto = dopoIlTesto
        .then(() => scrittore.svuotato())
        .then(async () => {
          if (schedeRicevute) {
            const allergeni = Array.isArray(dati.allergeni_utente) ? dati.allergeni_utente : [];
            await compari("/render/schede", { schede: schedeRicevute, allergeni_utente: allergeni }, slot.schede, PEZZI_SCHEDE, () => {
              slot.schede.closest(".bgrid").classList.add("con-margine");
            });
          }
          if (fontiRicevute) await compari("/render/fonti", { fonti: fontiRicevute, testo: testoTotale }, slot.fonti, PEZZI_FONTI);
        })
        .catch((e) => console.error(e));
    }

    try {
      const id = await assicuraConversazione();
      mia = id;
      inVolo = { id, attesa };
      aggiornaComposer();
      const corpo = new URLSearchParams({ messaggio: testo });
      const r = await fetch(`/c/${id}/invia`, { method: "POST", body: corpo });
      if (!r.ok || !r.body) throw new Error(`Risposta inattesa (${r.status}).`);
      aggiornaElenco();
      const lettore = r.body.getReader(), dec = new TextDecoder();
      let buffer = "";
      for (;;) {
        const { done, value } = await lettore.read();
        if (done) break;
        buffer += dec.decode(value, { stream: true });
        const { completi, resto } = blocchi(buffer);
        buffer = resto;
        for (const b of completi) {
          const ev = leggiEvento(b);
          if (!ev) continue;
          if (ev.nome === "strumento_inizio") {
            const riga = nodo(`<div class="run" data-nome="${esc(ev.dati.nome)}"><span class="tk">${ICONE.ok}</span>${esc(ETICHETTE_STRUMENTI[ev.dati.nome] || ev.dati.nome)}</div>`);
            passi.appendChild(riga);
          } else if (ev.nome === "strumento_fine") {
            const riga = [...passi.children].reverse().find((n) => n.dataset.nome === ev.dati.nome && n.classList.contains("run"));
            if (riga) { riga.classList.remove("run"); riga.classList.add(ev.dati.esito === "errore" ? "ko" : "done"); }
          } else if (ev.nome === "token") {
            sk.hidden = true; passi.hidden = true; att.hidden = true; live.hidden = false;
            testoTotale += ev.dati.testo;
            scrittore.aggiungi(ev.dati.testo);
          } else if (ev.nome === "fonti") {
            if (Array.isArray(ev.dati.fonti) && ev.dati.fonti.length) {
              idFonti = new Set(ev.dati.fonti.map(idFonte));
              fontiRicevute = ev.dati.fonti;
            }
          } else if (ev.nome === "errore") {
            errore = ev.dati.messaggio || "Errore sconosciuto.";
          } else if (ev.nome === "fine") {
            concluso = true;
            if (Array.isArray(ev.dati.schede_prodotto) && ev.dati.schede_prodotto.length) schedeRicevute = ev.dati.schede_prodotto;
            componiFinale(ev.dati);
          }
          if (attesa.isConnected) vaiInFondo(false);
        }
      }
      if (!concluso && !errore) errore = "La connessione si è interrotta prima della fine della risposta.";
    } catch (e) {
      errore = e.message || "Errore di rete.";
    }

    if (errore) {
      mostraErrore(attesa, errore, testo);
    } else {
      await dopoIlTesto;
      await scrittore.svuotato();
      scrittore.rifinisci(idFonti);
      const finite = attesa.getAnimations({ subtree: true }).filter((an) => an.effect.getTiming().iterations !== Infinity);
      await Promise.allSettled(finite.map((an) => an.finished));
      if (attesa.isConnected) await sostituisciConSalvato(attesa, live, mia);
    }
    inVolo = null;
    aggiornaElenco();
    inCorso = false;
    bottone.disabled = false;
    aggiornaComposer();
    if (!mia || app.dataset.conv === mia) {
      campo.focus();
      vaiInFondo(true);
    }
  }

  document.addEventListener("click", (e) => {
    const colpita = e.target.closest(".cit, .note li");
    if (!colpita || e.target.closest("a")) return;
    const risposta = colpita.closest("article.a");
    if (!risposta) return;
    const n = colpita.dataset.n;
    const eraAccesa = colpita.classList.contains("lit");
    risposta.querySelectorAll(".lit").forEach((x) => x.classList.remove("lit"));
    if (eraAccesa) return;
    risposta.querySelectorAll(`[data-n="${n}"]`).forEach((x) => x.classList.add("lit"));
    if (colpita.classList.contains("cit")) risposta.querySelector(`.note li[data-n="${n}"]`)?.scrollIntoView({ block: "nearest" });
  });

  function nasceDalCampo(bolla, da) {
    if (riduciMovimento.matches || !bolla.animate) return;
    const a = bolla.getBoundingClientRect();
    const dx = da.right - 60 - a.right;
    const dy = da.top + da.height / 2 - (a.top + a.height / 2);
    bolla.style.transformOrigin = "100% 100%";
    bolla.animate(
      [{ transform: `translate(${dx}px, ${dy}px) scale(.55)`, opacity: 0.25 }, { transform: "none", opacity: 1 }],
      { duration: 260, easing: "cubic-bezier(.2,.8,.2,1)" }
    );
  }

  function mostraErrore(attesa, messaggio, testo) {
    const err = nodo(
      `<div class="err" role="alert">${mascotte("hmm", "md")}<div><b>Non sono riuscito a rispondere</b><p></p><button type="button">Riprova</button></div></div>`
    );
    err.querySelector("p").textContent = messaggio;
    err.querySelector("button").addEventListener("click", () => { err.remove(); invia(testo); });
    attesa.replaceWith(err);
  }

  async function sostituisciConSalvato(attesa, live, id) {
    try {
      const r = await fetch(`/c/${id}/ultimo`);
      if (!r.ok || r.status === 204) throw new Error("vuoto");
      const nuovo = nodo(await r.text());
      if (!nuovo) throw new Error("vuoto");
      const testoSalvato = nuovo.querySelector(".testo");
      if (testoSalvato && !live.hidden) testoSalvato.replaceWith(live);
      nuovo.classList.add("fermo");
      attesa.replaceWith(nuovo);
    } catch (e) {
      attesa.removeAttribute("aria-busy");
      attesa.querySelector(".extra-fonti")?.after(nodo('<p class="disc">Risposta ricevuta ma non riesco a caricare strumenti e note. Ricarica la pagina per vederli.</p>'));
    }
  }

  function aggiornaElenco() {
    if (!window.htmx || !app.dataset.conv) return;
    htmx.ajax("GET", `/sidebar?corrente=${encodeURIComponent(app.dataset.conv)}`, { target: "#convs", swap: "outerHTML" }).then(() => {
      sincronizzaTitolo();
      segnaLive();
    });
  }
  function sincronizzaTitolo() {
    const attuale = document.querySelector('.cv[aria-current="true"] .t');
    const titolo = document.querySelector(".mh h2");
    if (attuale && titolo && titolo.textContent !== attuale.textContent) {
      titolo.textContent = attuale.textContent;
      document.title = attuale.textContent;
    }
    segnaLive();
  }
  /* cambio conversazione senza ricaricare la pagina */
  const RE_URL = /^\/(?:c\/([0-9a-f-]{36}))?$/i;
  const slot = document.getElementById("slot");
  const carica = document.getElementById("carica");
  const titoloH = document.querySelector(".mh h2");
  let tokenVai = 0, timerSlot = 0;

  const pausa = (ms) => new Promise((risolvi) => setTimeout(risolvi, ms));

  function segnaCorrente(id) {
    document.querySelectorAll(".cv").forEach((cv) => {
      const a = cv.querySelector(".tx");
      if (a && a.getAttribute("href") === `/c/${id}`) cv.setAttribute("aria-current", "true");
      else cv.removeAttribute("aria-current");
    });
  }
  function segnaLive() {
    document.querySelectorAll(".cv.live").forEach((cv) => cv.classList.remove("live"));
    if (inVolo) document.querySelector(`.cv .tx[href="/c/${inVolo.id}"]`)?.closest(".cv")?.classList.add("live");
  }
  function aggiornaComposer() {
    const altra = inVolo && inVolo.id !== (app.dataset.conv || "");
    campo.placeholder = altra ? "Gnam sta rispondendo in un'altra conversazione" : "Scrivi una domanda";
  }

  async function vai(url, push) {
    const id = (RE_URL.exec(url) || [])[1] || "";
    apriMenu(false);
    if (id === (app.dataset.conv || "")) return;
    const mio = ++tokenVai;
    segnaCorrente(id);
    msgs.classList.add("out");
    titoloH.classList.add("out");
    clearTimeout(timerSlot);
    slot.classList.remove("on");
    const lento = setTimeout(() => { if (mio === tokenVai) carica.hidden = false; }, 300);

    let doc;
    try {
      const [r] = await Promise.all([fetch(url, { headers: { Accept: "text/html" } }), pausa(130)]);
      if (!r.ok) throw new Error(`Risposta ${r.status}`);
      doc = new DOMParser().parseFromString(await r.text(), "text/html");
      if (!doc.getElementById("msgs")) throw new Error("Pagina senza conversazione");
    } catch (e) {
      clearTimeout(lento);
      if (mio === tokenVai) location.href = url;
      return;
    }
    clearTimeout(lento);
    if (mio !== tokenVai) return;

    const nuovi = [...doc.getElementById("msgs").children].map((n) => document.importNode(n, true));
    nuovi.forEach((n, i) => {
      if (!n.matches(".u, .a, .err")) return;
      if (i >= nuovi.length - 4) { n.classList.add("st"); n.style.setProperty("--i", String(i - (nuovi.length - 4))); }
      else n.classList.add("fermo");
    });
    msgs.replaceChildren(...nuovi);
    titoloH.textContent = doc.querySelector(".mh h2").textContent;
    document.title = doc.title;
    app.dataset.conv = id;
    if (push) history.pushState(null, "", url);
    if (inVolo && inVolo.id === id) msgs.append(inVolo.attesa);
    aggiornaComposer();

    carica.hidden = true;
    msgs.style.scrollBehavior = "auto";
    msgs.scrollTop = msgs.scrollHeight;
    requestAnimationFrame(() => { msgs.style.scrollBehavior = ""; });
    msgs.classList.remove("out");
    titoloH.classList.remove("out");
    slot.classList.add("on");
    timerSlot = setTimeout(() => slot.classList.remove("on"), 1100);
    if (!mobile.matches) campo.focus();
  }

  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest("a[href]");
    if (!a || !app.contains(a) || !RE_URL.test(a.getAttribute("href"))) return;
    e.preventDefault();
    vai(a.getAttribute("href"), true);
  });
  window.addEventListener("popstate", () => vai(location.pathname, false));
})();
