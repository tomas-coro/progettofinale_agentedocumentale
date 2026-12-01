import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator

from .config import MESSAGGIO_MAX_CARATTERI


class ConversazioneRiga(BaseModel):
    id: uuid.UUID
    titolo: str
    aggiornata_il: datetime
    fissata_il: datetime | None = None
    posizione_fissata: int | None = None


class ConversazioneCestino(ConversazioneRiga):
    eliminata_il: datetime
    scade_il: datetime


class Corrispondenza(BaseModel):
    id: uuid.UUID
    ruolo: str
    contenuto: str


class RisultatoRicerca(ConversazioneRiga):
    eliminata_il: datetime | None = None
    nel_titolo: bool
    corrispondenze: list[Corrispondenza]


class OrdineFissate(BaseModel):
    ids: list[uuid.UUID] = Field(max_length=50)


class AllergeniUtente(BaseModel):
    allergeni: list[str] = Field(max_length=30)

    @field_validator("allergeni")
    @classmethod
    def nomi_validi(cls, valore: list[str]) -> list[str]:
        puliti = []
        for nome in valore:
            nome = nome.strip().lower()
            if not re.fullmatch(r"[a-z_]{2,40}|altro:[^\s].{0,60}", nome):
                raise ValueError(f"Nome di allergene non valido: {nome!r}")
            if nome not in puliti:
                puliti.append(nome)
        return puliti


class ElencoId(BaseModel):
    ids: list[uuid.UUID] = Field(min_length=1, max_length=200)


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


class Modifica(BaseModel):
    titolo: str | None = Field(default=None, min_length=1, max_length=120)
    fissata: bool | None = None

    @model_validator(mode="after")
    def almeno_un_campo(self):
        if self.titolo is None and self.fissata is None:
            raise ValueError("Indica almeno uno tra titolo e fissata")
        return self
