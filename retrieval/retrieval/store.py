"""Modello di embedding e collezione Chroma condivisi da ingestion e ricerca."""

from functools import lru_cache

import chromadb
from fastembed import TextEmbedding

from retrieval import config


@lru_cache(maxsize=1)
def _modello() -> TextEmbedding:
    return TextEmbedding(model_name=config.EMBEDDING_MODEL, cache_dir=config.EMBEDDING_CACHE)


def _e5() -> bool:
    # I modelli e5 sono addestrati con i prefissi "query: " e "passage: ".
    return "e5" in config.EMBEDDING_MODEL.lower()


def embed_documenti(testi: list[str]) -> list[list[float]]:
    testi = [f"passage: {t}" for t in testi] if _e5() else testi
    return [v.tolist() for v in _modello().embed(testi, batch_size=16)]


def embed_query(testo: str) -> list[float]:
    testo = f"query: {testo}" if _e5() else testo
    return next(iter(_modello().embed([testo]))).tolist()


@lru_cache(maxsize=1)
def client() -> chromadb.ClientAPI:
    if config.CHROMA_HOST:
        return chromadb.HttpClient(host=config.CHROMA_HOST, port=config.CHROMA_PORT)
    return chromadb.PersistentClient(path=config.CHROMA_PATH)


def collezione(crea: bool = False) -> chromadb.Collection:
    if crea:
        return client().get_or_create_collection(
            config.COLLECTION,
            metadata={"hnsw:space": "cosine", "embedding_model": config.EMBEDDING_MODEL},
            embedding_function=None,
        )
    return client().get_collection(config.COLLECTION, embedding_function=None)
