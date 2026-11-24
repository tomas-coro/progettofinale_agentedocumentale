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
    "contiene": ("Contiene", "presente"),
    "tracce": ("Tracce", "tracce"),
    "assente": ("Assente", "assente"),
    "non_verificabile": ("Non verificabile", "nv"),
}


def markdown(testo: str) -> Markup:
    return Markup(_markdown.render(testo or ""))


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


def numero(valore) -> str:
    if isinstance(valore, bool) or not isinstance(valore, (int, float)):
        return "n.d."
    if float(valore).is_integer():
        return str(int(valore))
    return f"{valore:.1f}".replace(".", ",")


def righe_100g(per_100g: dict | None) -> list[tuple[str, str, str]]:
    valori = per_100g or {}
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
