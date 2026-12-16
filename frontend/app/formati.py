import math
import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

from markupsafe import Markup
from markdown_it import MarkdownIt

FUSO = ZoneInfo("Europe/Rome")
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
        "agosto", "settembre", "ottobre", "novembre", "dicembre"]

_markdown = MarkdownIt("js-default").enable("table")

ETICHETTE_100G = {
    "energia_kcal": ("Energia", "kcal"),
    "grassi": ("Grassi", "g"),
    "grassi_saturi": ("di cui saturi", "g"),
    "carboidrati": ("Carboidrati", "g"),
    "zuccheri": ("Zuccheri", "g"),
    "fibre": ("Fibre", "g"),
    "proteine": ("Proteine", "g"),
    "sale": ("Sale", "g"),
}

ESITI_ALLERGENE = {
    "presente": ("Contiene", "presente"),
    "tracce": ("Tracce", "tracce"),
    "assente": ("Assente", "assente"),
    "non_verificabile": ("Non verificabile", "nv"),
}


RE_CITAZIONE = re.compile(r"\[Direttiva (\d+), p\. (\d+)\]")
RE_SALTA = re.compile(r"(<pre[\s\S]*?</pre>|<code[\s\S]*?</code>|<[^>]+>)")

TITOLI_VERDETTO = {
    "presente": "Da evitare",
    "tracce": "Possibili tracce",
    "nv": "Non verificabile",
    "assente": "Nessuna corrispondenza dichiarata",
}


def _citazioni_numerate(html: str, validi: set) -> tuple[str, list]:
    ordine: list = []

    def sostituisci(m):
        identificativo = f"d{m.group(1)}-p{m.group(2)}"
        if identificativo not in validi:
            return m.group(0)
        if identificativo not in ordine:
            ordine.append(identificativo)
        n = ordine.index(identificativo) + 1
        return f'<button type="button" class="cit" data-id="{identificativo}" data-n="{n}" aria-label="Vai alla nota {n}">{n}</button>'

    parti = RE_SALTA.split(html)
    for i in range(0, len(parti), 2):
        parti[i] = RE_CITAZIONE.sub(sostituisci, parti[i])
    return "".join(parti), ordine


def id_fonte(fonte: dict) -> str | None:
    direttiva, pagina = fonte.get("direttiva"), fonte.get("pagina")
    if isinstance(direttiva, int) and isinstance(pagina, int):
        return f"d{direttiva}-p{pagina}"
    return None


def _fonti_per_id(fonti) -> dict:
    per_id: dict = {}
    for f in fonti or []:
        if isinstance(f, dict) and id_fonte(f):
            per_id.setdefault(id_fonte(f), f)
    return per_id


ALLERGENI_MENU = [{"k": k, "nome": k.replace("_", " ")} for k in (
    "glutine", "crostacei", "uova", "pesce", "arachidi", "soia", "latte",
    "frutta_a_guscio", "sedano", "senape", "sesamo", "solfiti", "lupini", "molluschi",
)]


def allergeni_validi(valori) -> list[str]:
    ammessi = {a["k"] for a in ALLERGENI_MENU}
    if not isinstance(valori, list) or not all(isinstance(v, str) and (v in ammessi or v.startswith("altro:")) for v in valori):
        raise ValueError("Allergeni non validi")
    return valori


def nome_allergene(nome: str) -> str:
    return nome.removeprefix("altro:").replace("_", " ")


def markdown(testo: str, fonti=None) -> Markup:
    html = _markdown.render(testo or "")
    if fonti:
        html, _ = _citazioni_numerate(html, set(_fonti_per_id(fonti)))
    return Markup(html)


def note(fonti, testo: str) -> list[dict]:
    per_id = _fonti_per_id(fonti)
    _, ordine = _citazioni_numerate(_markdown.render(testo or ""), set(per_id))
    ordinate = [per_id[i] for i in ordine] + [f for i, f in per_id.items() if i not in ordine]
    return [{"n": n, "id": id_fonte(f), "fonte": f, "citata": id_fonte(f) in ordine} for n, f in enumerate(ordinate, 1)]


def _elenco_nomi(nomi: list[str]) -> str:
    return nomi[0] if len(nomi) == 1 else ", ".join(nomi[:-1]) + " e " + nomi[-1]


def verdetto(scheda: dict, allergeni_utente) -> dict | None:
    dichiarati = [a.strip().lower() for a in (allergeni_utente or []) if isinstance(a, str) and a.strip()]
    if not dichiarati:
        return None
    esiti = {}
    for a in scheda.get("allergeni") or []:
        if isinstance(a, dict) and isinstance(a.get("allergene"), str):
            esiti[a["allergene"].strip().lower()] = a.get("esito")
    per_classe: dict[str, list[str]] = {"presente": [], "tracce": [], "nv": [], "assente": []}
    for nome in dichiarati:
        per_classe[esito_allergene(esiti.get(nome))[1]].append(nome_allergene(nome))
    if per_classe["presente"]:
        classe, dettaglio = "presente", f"Contiene {_elenco_nomi(per_classe['presente'])}, che hai dichiarato"
    elif per_classe["tracce"]:
        classe, dettaglio = "tracce", f"Può contenere tracce di {_elenco_nomi(per_classe['tracce'])}"
    elif per_classe["nv"]:
        classe, dettaglio = "nv", f"Non ho il dato su {_elenco_nomi(per_classe['nv'])}: controlla l'etichetta"
    else:
        classe, dettaglio = "assente", f"Per {_elenco_nomi(per_classe['assente'])} il dato risulta assente. Controlla comunque l'etichetta"
    return {"classe": classe, "titolo": TITOLI_VERDETTO[classe], "dettaglio": dettaglio}


def quando(valore: str | datetime, adesso: datetime | None = None) -> str:
    data = datetime.fromisoformat(valore) if isinstance(valore, str) else valore
    data = data.astimezone(FUSO)
    oggi = (adesso or datetime.now(FUSO)).astimezone(FUSO).date()
    giorni = (oggi - data.date()).days
    if giorni == 0:
        return f"oggi, {data:%H:%M}"
    if giorni == 1:
        return f"ieri, {data:%H:%M}"
    return f"{data.day} {MESI[data.month - 1]}"


def scadenza(valore: str | datetime, adesso: datetime | None = None) -> str:
    data = datetime.fromisoformat(valore) if isinstance(valore, str) else valore
    ora = adesso or datetime.now(data.tzinfo)
    giorni = math.ceil((data - ora).total_seconds() / 86400)
    if giorni <= 0:
        return "scade oggi"
    if giorni == 1:
        return "scade domani"
    return f"restano {giorni} giorni"


def numero(valore) -> str:
    if isinstance(valore, bool) or not isinstance(valore, (int, float)):
        return "n.d."
    if float(valore).is_integer():
        return str(int(valore))
    return f"{valore:.1f}".replace(".", ",")


def righe_100g(valori_100g: dict | None) -> list[tuple[str, str, str]]:
    valori = valori_100g or {}
    noti = [k for k in ETICHETTE_100G if k in valori]
    altri = sorted(k for k in valori if k not in ETICHETTE_100G)
    risultato = []
    for chiave in noti + altri:
        etichetta, unita = ETICHETTE_100G.get(chiave, (chiave.replace("_", " ").capitalize(), ""))
        risultato.append((etichetta, numero(valori[chiave]), unita))
    return risultato


def esito_allergene(esito: str) -> tuple[str, str]:
    return ESITI_ALLERGENE.get(esito, ESITI_ALLERGENE["non_verificabile"])


def url_sicuro(url) -> str | None:
    if isinstance(url, str) and url.startswith(("http://", "https://")):
        return url
    return None


def _normalizza_con_indici(testo: str) -> tuple[str, list[int]]:
    caratteri, indici = [], []
    for i, c in enumerate(testo):
        for n in unicodedata.normalize("NFD", c.lower()):
            if not unicodedata.combining(n):
                caratteri.append(n)
                indici.append(i)
    return "".join(caratteri), indici


def _trova(testo: str, q: str) -> tuple[int, int] | None:
    ago, _ = _normalizza_con_indici(q.strip())
    if not ago:
        return None
    pagliaio, indici = _normalizza_con_indici(testo)
    pos = pagliaio.find(ago)
    if pos < 0:
        return None
    return indici[pos], indici[pos + len(ago) - 1] + 1


def evidenzia(testo: str, q: str) -> Markup:
    trovato = _trova(testo, q)
    if not trovato:
        return Markup.escape(testo)
    a, b = trovato
    return Markup.escape(testo[:a]) + Markup("<mark>") + Markup.escape(testo[a:b]) + Markup("</mark>") + Markup.escape(testo[b:])


def frammento(testo: str, q: str, prima: int = 28, dopo: int = 70) -> Markup:
    una_riga = " ".join(testo.split())
    trovato = _trova(una_riga, q)
    if not trovato:
        return Markup.escape(una_riga[: prima + dopo])
    a, b = trovato
    inizio = max(0, a - prima)
    fine = min(len(una_riga), b + dopo)
    pezzo = una_riga[inizio:fine]
    return evidenzia(("…" if inizio > 0 else "") + pezzo + ("…" if fine < len(una_riga) else ""), q)
