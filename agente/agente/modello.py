"""Modello linguistico reale: Gemma servito da LM Studio con API compatibile OpenAI."""

from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from agente.config import Impostazioni


def crea_modelli(imp: Impostazioni, strumenti: list[BaseTool]):
    """Restituisce (modello per il nodo agente, modello per il router).

    Il router riceve il modello «semplice»: lo schema JSON della risposta
    lo applica già il nodo router (vedi router.py), così vive in un posto solo.
    """
    modello = ChatOpenAI(
        base_url=imp.lmstudio_base_url,
        api_key="lm-studio",  # LM Studio non controlla la chiave, ma il client ne vuole una
        model=imp.modello,
        timeout=imp.llm_timeout_s,
        streaming=True,  # i token arrivano uno alla volta (stream "messages" di LangGraph)
        temperature=0.2,  # risposte poco creative: meglio per dati e allergeni
    )
    return modello.bind_tools(strumenti), modello
