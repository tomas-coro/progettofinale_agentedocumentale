"""Modelli linguistici finti per i test: nessuna chiamata a LM Studio.

`ModelloFinto` restituisce risposte preparate in anticipo, nell'ordine dato.
`ModelloRotto` simula LM Studio spento (errore di connessione).
"""

import json
from collections.abc import Iterator
from typing import Any

import httpx
import openai
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult


class ModelloFinto(BaseChatModel):
    """Restituisce le `risposte` in ordine e registra i messaggi ricevuti."""

    risposte: list[AIMessage]
    chiamate: list[list[BaseMessage]] = []  # messaggi ricevuti a ogni chiamata
    prossima: int = 0  # indice della prossima risposta

    def __init__(self, risposte: list[AIMessage], **kwargs: Any):
        # Permette di scrivere ModelloFinto([...]) invece di ModelloFinto(risposte=[...]).
        super().__init__(risposte=risposte, **kwargs)

    @property
    def _llm_type(self) -> str:
        return "modello-finto"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ModelloFinto":
        # Il modello finto non usa davvero gli strumenti: restituisce sé stesso.
        return self

    def bind(self, **kwargs: Any) -> "ModelloFinto":
        # Idem per le opzioni (es. response_format del router).
        return self

    def _prendi_risposta(self, messages: list[BaseMessage]) -> AIMessage:
        self.chiamate.append(list(messages))
        # Una copia: LangChain assegna un id al messaggio restituito; con lo stesso
        # oggetto ripetuto, add_messages sostituirebbe il messaggio precedente invece di aggiungerlo.
        risposta = self.risposte[self.prossima].model_copy()
        self.prossima += 1
        return risposta

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self._prendi_risposta(messages))])

    def _stream(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        """Emette il testo parola per parola; le tool_calls arrivano nell'ultimo pezzo."""
        risposta = self._prendi_risposta(messages)
        parole = risposta.content.split(" ") if risposta.content else []
        for i, parola in enumerate(parole):
            testo = parola if i == len(parole) - 1 else parola + " "
            pezzo = ChatGenerationChunk(message=AIMessageChunk(content=testo))
            if run_manager:
                run_manager.on_llm_new_token(testo, chunk=pezzo)
            yield pezzo
        if risposta.tool_calls:
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        {"name": tc["name"], "args": _json(tc["args"]), "id": tc["id"], "index": i}
                        for i, tc in enumerate(risposta.tool_calls)
                    ],
                )
            )


class ModelloRotto(BaseChatModel):
    """Simula LM Studio non raggiungibile."""

    @property
    def _llm_type(self) -> str:
        return "modello-rotto"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ModelloRotto":
        return self

    def bind(self, **kwargs: Any) -> "ModelloRotto":
        return self

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        raise openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio-finto/v1"))

    def _stream(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any):
        raise openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio-finto/v1"))


class ModelloCheCade(BaseChatModel):
    """Emette alcune parole e poi simula la caduta di LM Studio a metà risposta."""

    parole: list[str] = ["Ecco ", "la ", "risposta "]
    # Eccezione da sollevare dopo le parole; None = errore di connessione di openai.
    eccezione: Any = None

    @property
    def _llm_type(self) -> str:
        return "modello-che-cade"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ModelloCheCade":
        return self

    def bind(self, **kwargs: Any) -> "ModelloCheCade":
        return self

    def _errore(self) -> Exception:
        return self.eccezione or openai.APIConnectionError(request=httpx.Request("POST", "http://lmstudio-finto/v1"))

    def _generate(self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:
        # Senza streaming (es. nei test dei singoli nodi) LangChain chiama questo metodo.
        raise self._errore()

    def _stream(
        self, messages: list[BaseMessage], stop: Any = None, run_manager: Any = None, **kwargs: Any
    ) -> Iterator[ChatGenerationChunk]:
        for parola in self.parole:
            pezzo = ChatGenerationChunk(message=AIMessageChunk(content=parola))
            if run_manager:
                run_manager.on_llm_new_token(parola, chunk=pezzo)
            yield pezzo
        raise self._errore()


def _json(argomenti: dict) -> str:
    """Gli argomenti delle tool_call in streaming viaggiano come testo JSON."""
    return json.dumps(argomenti)
