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

  /* elenco conversazioni: scorri a sinistra per eliminare */
  const SOGLIA = 48, LARGHEZZA = 96;
  function chiudiRighe(tranne) {
    document.querySelectorAll(".cv.sw").forEach((cv) => {
      if (cv !== tranne) { cv.classList.remove("sw"); cv.querySelector(".row").style.transform = ""; }
    });
  }
  function apriRiga(cv, aperta) {
    cv.classList.toggle("sw", aperta);
    cv.querySelector(".row").style.transform = aperta ? `translateX(-${LARGHEZZA}px)` : "";
  }
  document.addEventListener("click", (e) => {
    const x = e.target.closest('[data-azione="mostra-elimina"]');
    if (x) { const cv = x.closest(".cv"); chiudiRighe(cv); apriRiga(cv, !cv.classList.contains("sw")); return; }
    if (!e.target.closest(".cv")) chiudiRighe(null);
  });
  let trascina = null;
  document.addEventListener("pointerdown", (e) => {
    const riga = e.target.closest(".cv .row");
    if (!riga || e.pointerType === "mouse") return;
    trascina = { riga, cv: riga.closest(".cv"), x: e.clientX, y: e.clientY, dx: 0, attivo: false, base: riga.closest(".cv").classList.contains("sw") ? -LARGHEZZA : 0 };
  });
  document.addEventListener("pointermove", (e) => {
    if (!trascina) return;
    const dx = e.clientX - trascina.x, dy = e.clientY - trascina.y;
    if (!trascina.attivo) {
      if (Math.abs(dx) < 8 || Math.abs(dy) > Math.abs(dx)) return;
      trascina.attivo = true;
      trascina.riga.classList.add("drag");
      trascina.riga.setPointerCapture(e.pointerId);
      chiudiRighe(trascina.cv);
    }
    trascina.dx = Math.max(-LARGHEZZA, Math.min(0, trascina.base + dx));
    trascina.riga.style.transform = `translateX(${trascina.dx}px)`;
  });
  function finisciTrascinamento() {
    if (!trascina) return;
    const { riga, cv, dx, attivo } = trascina;
    riga.classList.remove("drag");
    if (attivo) {
      apriRiga(cv, dx < -SOGLIA);
      riga.addEventListener("click", (ev) => ev.preventDefault(), { once: true, capture: true });
    }
    trascina = null;
  }
  document.addEventListener("pointerup", finisciTrascinamento);
  document.addEventListener("pointercancel", finisciTrascinamento);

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

  async function invia(testo) {
    inCorso = true;
    bottone.disabled = true;
    campo.value = "";
    adattaCampo();
    const vuoto = document.getElementById("vuoto");
    if (vuoto) vuoto.remove();

    const utente = nodo('<div class="u"></div>');
    utente.textContent = testo;
    msgs.appendChild(utente);

    const attesa = nodo(
      '<article class="a pending" aria-busy="true"><div class="sk" aria-hidden="true"><i></i><i></i><i></i></div>' +
      '<div class="testo-live" hidden></div><div class="steps" role="status" aria-live="polite"></div></article>'
    );
    msgs.appendChild(attesa);
    vaiInFondo(true);

    const sk = attesa.querySelector(".sk"), live = attesa.querySelector(".testo-live"), passi = attesa.querySelector(".steps");
    let errore = null, concluso = false;

    try {
      const id = await assicuraConversazione();
      const corpo = new URLSearchParams({ messaggio: testo });
      const r = await fetch(`/c/${id}/invia`, { method: "POST", body: corpo });
      if (!r.ok || !r.body) throw new Error(`Risposta inattesa (${r.status}).`);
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
            sk.hidden = true; live.hidden = false;
            live.textContent += ev.dati.testo;
          } else if (ev.nome === "errore") {
            errore = ev.dati.messaggio || "Errore sconosciuto.";
          } else if (ev.nome === "fine") {
            concluso = true;
          }
          vaiInFondo(false);
        }
      }
      if (!concluso && !errore) errore = "La connessione si è interrotta prima della fine della risposta.";
    } catch (e) {
      errore = e.message || "Errore di rete.";
    }

    if (errore) {
      mostraErrore(attesa, errore, testo);
    } else {
      await sostituisciConSalvato(attesa);
    }
    aggiornaElenco();
    inCorso = false;
    bottone.disabled = false;
    campo.focus();
    vaiInFondo(true);
  }

  function mostraErrore(attesa, messaggio, testo) {
    const err = nodo(
      `<div class="err" role="alert">${ICONE.avviso}<div><b>Non sono riuscito a rispondere</b><p></p><button type="button">Riprova</button></div></div>`
    );
    err.querySelector("p").textContent = messaggio;
    err.querySelector("button").addEventListener("click", () => { err.remove(); invia(testo); });
    attesa.replaceWith(err);
  }

  async function sostituisciConSalvato(attesa) {
    try {
      const r = await fetch(`/c/${app.dataset.conv}/ultimo`);
      if (!r.ok || r.status === 204) throw new Error("vuoto");
      const html = await r.text();
      const nuovo = nodo(html);
      if (!nuovo) throw new Error("vuoto");
      attesa.replaceWith(nuovo);
    } catch (e) {
      attesa.removeAttribute("aria-busy");
      const nota = nodo('<p class="disc">Risposta ricevuta ma non riesco a caricarla formattata. Ricarica la pagina per vederla.</p>');
      attesa.appendChild(nota);
    }
  }

  function aggiornaElenco() {
    if (!window.htmx || !app.dataset.conv) return;
    htmx.ajax("GET", `/sidebar?corrente=${encodeURIComponent(app.dataset.conv)}`, { target: "#convs", swap: "outerHTML" }).then(() => {
      const attuale = document.querySelector('.cv[aria-current="true"] .t');
      const titolo = document.querySelector(".mh h2");
      if (attuale && titolo && titolo.textContent !== attuale.textContent) {
        titolo.textContent = attuale.textContent;
        document.title = attuale.textContent;
      }
    });
  }
})();
