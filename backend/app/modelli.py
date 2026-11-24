import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from .config import MESSAGGIO_MAX_CARATTERI


class ConversazioneRiga(BaseModel):
    id: uuid.UUID
    titolo: str
    aggiornata_il: datetime


class Messaggio(BaseModel):
    id: uuid.UUID
    ruolo: str
    contenuto: str
    fonti: list[Any]
    strumenti: list[Any]
    schede_prodotto: list[Any]
    errore: bool
    creato_il: datetime


class Conversazione(ConversazioneRiga):
    creata_il: datetime
    allergeni_utente: list[str]
    messaggi: list[Messaggio]


class NuovoMessaggio(BaseModel):
    messaggio: str = Field(min_length=1, max_length=MESSAGGIO_MAX_CARATTERI)


class Rinomina(BaseModel):
    titolo: str = Field(min_length=1, max_length=120)
