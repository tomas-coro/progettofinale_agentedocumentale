"""Impostazioni del servizio agente, lette da variabili d'ambiente o dal file `.env`.

Ogni campo corrisponde a una variabile con lo stesso nome in maiuscolo,
per esempio `modello` ← `MODELLO`. I valori qui sotto sono i default.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Impostazioni(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Modello linguistico servito da LM Studio (API compatibile OpenAI).
    lmstudio_base_url: str = "http://host.docker.internal:1234/v1"
    modello: str = "gemma-4-e4b"
    llm_timeout_s: float = 120

    # Indirizzo del server MCP con gli strumenti.
    mcp_url: str = "http://mcp:8000/mcp"
    mcp_tentativi_extra: int = 2  # nuovi tentativi se il server MCP ha un guasto tecnico
    mcp_pausa_s: float = 1.0  # attesa tra un tentativo e l'altro

    # Limiti del grafo e del contesto.
    max_iterazioni: int = 6  # chiamate al modello per turno
    cronologia_max_messaggi: int = 6  # messaggi precedenti tenuti (3 scambi)
    contesto_budget_token: int = 6000  # stima: caratteri / 4
    passaggio_max_caratteri: int = 800
    prodotti_recenti_max: int = 5
