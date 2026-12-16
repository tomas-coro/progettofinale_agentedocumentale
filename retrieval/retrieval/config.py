import os
from pathlib import Path

# Cartella retrieval/ del repository (valida con l'installazione in modalità editable).
# In Docker i percorsi si impostano con le variabili d'ambiente.
ROOT = Path(__file__).resolve().parent.parent

PDF_PATH = Path(os.getenv("RAG_PDF_PATH", ROOT / "dati" / "linee_guida_crea_2018.pdf"))
FONTE = "Linee guida per una sana alimentazione - Revisione 2018 (CREA)"

# CHROMA_HOST impostato -> server Chroma esterno; altrimenti database incorporato su disco.
CHROMA_HOST = os.getenv("CHROMA_HOST", "")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
CHROMA_PATH = os.getenv("CHROMA_PATH", str(ROOT / "chroma_db"))
COLLECTION = os.getenv("RAG_COLLECTION", "linee_guida_crea_2018")

EMBEDDING_MODEL = os.getenv("RAG_EMBEDDING_MODEL", "intfloat/multilingual-e5-large")
EMBEDDING_CACHE = os.getenv("RAG_EMBEDDING_CACHE", str(ROOT / ".cache" / "fastembed"))

CHUNK_MAX_CHARS = int(os.getenv("RAG_CHUNK_MAX_CHARS", "1200"))
CHUNK_OVERLAP_CHARS = int(os.getenv("RAG_CHUNK_OVERLAP_CHARS", "200"))

K_DEFAULT = int(os.getenv("RAG_K_DEFAULT", "5"))
K_MAX = int(os.getenv("RAG_K_MAX", "20"))
# Un passaggio è pertinente se la similarità supera SOGLIA_PERTINENZA, oppure se supera
# SOGLIA_MINIMA e contiene più di metà delle parole significative della query.
SOGLIA_PERTINENZA = float(os.getenv("RAG_SOGLIA_PERTINENZA", "0.82"))
SOGLIA_MINIMA = float(os.getenv("RAG_SOGLIA_MINIMA", "0.78"))
