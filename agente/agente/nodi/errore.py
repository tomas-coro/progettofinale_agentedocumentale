"""Nodo `errore`: chiude il turno quando qualcosa è andato storto (senza modello).

Si limita a fissare il codice di errore definitivo; il messaggio per l'utente
e l'evento SSE `errore` li prepara lo strato HTTP (api.py).
"""

from agente.stato import StatoAgente


def crea_nodo_errore(max_iterazioni: int):
    """Crea il nodo con il limite di giri configurato."""

    async def errore(stato: StatoAgente) -> dict:
        codice = stato.get("errore")
        # L'arco dopo l'agente arriva qui senza codice quando i giri sono finiti.
        if not codice and stato.get("iterazioni", 0) >= max_iterazioni:
            codice = "limite_iterazioni"
        # Non dovrebbe succedere: siamo qui ma nessuno ha detto perché.
        if not codice:
            codice = "errore_interno"
        return {"errore": codice}

    return errore
