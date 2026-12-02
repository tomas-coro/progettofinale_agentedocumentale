"""Ingestion: PDF -> paragrafi -> chunk -> embedding -> Chroma.

Uso:
    python -m retrieval.ingest            # indicizza (ricrea la collezione)
    python -m retrieval.ingest --se-vuota # indicizza solo se la collezione non esiste o è vuota
    python -m retrieval.ingest --esporta chunks.jsonl  # salva anche i chunk per ispezionarli
"""

import argparse
import json
import sys
import time

from retrieval import config
from retrieval.chunking import crea_chunk
from retrieval.parsing import estrai_paragrafi
from retrieval.store import client, collezione, embed_documenti

BATCH = 64


def gia_indicizzata() -> bool:
    try:
        return collezione().count() > 0
    except Exception:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--se-vuota", action="store_true", help="non fare nulla se l'indice esiste già")
    parser.add_argument("--esporta", metavar="FILE", help="scrive i chunk in formato JSONL")
    args = parser.parse_args()

    if args.se_vuota and gia_indicizzata():
        print(f"Collezione '{config.COLLECTION}' già presente ({collezione().count()} chunk): nulla da fare.")
        return
    if not config.PDF_PATH.exists():
        sys.exit(f"PDF non trovato: {config.PDF_PATH}")

    t0 = time.time()
    paragrafi = estrai_paragrafi(config.PDF_PATH)
    chunks = crea_chunk(paragrafi, config.CHUNK_MAX_CHARS, config.CHUNK_OVERLAP_CHARS)
    print(f"{len(paragrafi)} paragrafi -> {len(chunks)} chunk "
          f"(max {config.CHUNK_MAX_CHARS} caratteri, sovrapposizione {config.CHUNK_OVERLAP_CHARS})")

    if args.esporta:
        with open(args.esporta, "w", encoding="utf-8") as f:
            for c in chunks:
                f.write(json.dumps(c.__dict__, ensure_ascii=False) + "\n")
        print(f"Chunk esportati in {args.esporta}")

    try:
        client().delete_collection(config.COLLECTION)
    except Exception:
        pass
    col = collezione(crea=True)

    print(f"Calcolo embedding con {config.EMBEDDING_MODEL} (al primo avvio scarica il modello)...")
    for i in range(0, len(chunks), BATCH):
        lotto = chunks[i:i + BATCH]
        col.add(
            ids=[c.id for c in lotto],
            documents=[c.testo for c in lotto],
            embeddings=embed_documenti([c.testo_per_embedding() for c in lotto]),
            metadatas=[{
                "direttiva": c.direttiva,
                "titolo_direttiva": c.titolo_direttiva,
                "sezione": c.sezione,
                "pagina": c.pagina,
                "pagina_fine": c.pagina_fine,
                "fonte": config.FONTE,
            } for c in lotto],
        )
        print(f"  {min(i + BATCH, len(chunks))}/{len(chunks)}")
    print(f"Indicizzati {col.count()} chunk in '{config.COLLECTION}' in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
