"""Nodo `taglio_cronologia`: tiene solo i messaggi che entrano nel contesto del modello.

I modelli locali hanno un contesto piccolo: teniamo gli ultimi messaggi e,
se la stima dei token supera il budget, togliamo i più vecchi.
"""

from langchain_core.messages import BaseMessage, RemoveMessage

from agente.stato import StatoAgente


def stima_token(testo: str) -> int:
    """Stima grossolana: in media un token corrisponde a circa 4 caratteri."""
    return len(testo) // 4


def _token_messaggio(messaggio: BaseMessage) -> int:
    contenuto = messaggio.content if isinstance(messaggio.content, str) else str(messaggio.content)
    return stima_token(contenuto)


def crea_nodo_taglio(max_messaggi: int, budget_token: int, token_fissi: int):
    """Crea il nodo.

    - max_messaggi: quanti messaggi precedenti al turno tenere al massimo;
    - budget_token: token totali disponibili;
    - token_fissi: token già occupati da prompt di sistema e schemi degli strumenti.
    """

    async def taglio_cronologia(stato: StatoAgente) -> dict:
        messaggi = stato["messaggi"]
        precedenti, corrente = messaggi[:-1], messaggi[-1]

        # 1. Al massimo `max_messaggi` messaggi precedenti.
        tenuti = precedenti[-max_messaggi:] if max_messaggi > 0 else []

        # 2. Se si supera il budget, togliamo i più vecchi uno alla volta.
        def totale() -> int:
            return token_fissi + sum(_token_messaggio(m) for m in tenuti) + _token_messaggio(corrente)

        while tenuti and totale() > budget_token:
            tenuti = tenuti[1:]

        # 3. Se non entra nemmeno il messaggio corrente, non possiamo rispondere.
        if totale() > budget_token:
            return {"errore": "contesto_troppo_lungo"}

        # RemoveMessage chiede a LangGraph di togliere dallo stato i messaggi scartati.
        id_tenuti = {m.id for m in tenuti}
        tolti = [RemoveMessage(id=m.id) for m in precedenti if m.id not in id_tenuti]
        return {"messaggi": tolti} if tolti else {}

    return taglio_cronologia
