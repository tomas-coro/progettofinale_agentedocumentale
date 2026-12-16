"""Archi condizionali del grafo (specifica 5.3).

Ogni funzione guarda lo stato e restituisce il NOME del prossimo nodo.
Regola comune: se un nodo ha impostato `errore`, si va al nodo `errore`.
"""

from agente.stato import StatoAgente


def dopo_taglio(stato: StatoAgente) -> str:
    return "errore" if stato.get("errore") else "router"


def dopo_router(stato: StatoAgente) -> str:
    if stato.get("errore"):
        return "errore"
    # Nel dubbio (ambito mancante) si risponde normalmente.
    return "rifiuto" if stato.get("ambito") in ("fuori_ambito", "medico") else "agente"


def crea_dopo_agente(max_iterazioni: int):
    """Crea l'arco dopo il nodo agente, con il limite di giri configurato."""

    def dopo_agente(stato: StatoAgente) -> str:
        if stato.get("errore"):
            return "errore"
        ultimo = stato["messaggi"][-1]
        if getattr(ultimo, "tool_calls", None):
            # Il modello vuole altri strumenti: ci fermiamo se ha già fatto troppi giri.
            # Il nodo errore riconosce questo caso da iterazioni >= max (codice limite_iterazioni).
            return "errore" if stato.get("iterazioni", 0) >= max_iterazioni else "strumenti"
        return "finalizza"

    return dopo_agente


def dopo_strumenti(stato: StatoAgente) -> str:
    return "errore" if stato.get("errore") else "agente"
