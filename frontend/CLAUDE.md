# Front-end

- Regole generali del progetto: `../CLAUDE.md`. Il front-end usa solo l'API del back-end (`../docs/contratti.md`, sezione 3).
- Stack: FastAPI, Jinja, HTMX, JavaScript semplice senza framework. Gestione pacchetti con uv.
- Direzione grafica e componenti: `../docs/design-interfaccia.md`. I requisiti della traccia (sezione 5 del PDF) vincolano la struttura: due aree, fonti sotto la risposta.
- Il testo del modello non è mai HTML: Markdown con `html: false`, template con autoescape. "Non verificabile" non si mostra mai come "Assente".
- Lavoro grafico: prima mockup in `../mockups/`, approvazione, poi implementazione e `/ui-check`.
- La stessa pagina deve risultare identica in streaming e dopo il ricaricamento: il testo della risposta non va ricostruito in due modi diversi.
- Il codice pubblico non ha commenti.
