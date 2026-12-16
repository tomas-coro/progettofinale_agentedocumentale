# Immagine del server MCP. Va costruita dalla radice del repository:
#   docker build -f server_mcp/Dockerfile -t server_mcp .
FROM python:3.12-slim

# I sorgenti stanno in /src; si lavora in /app, così la cartella dei
# sorgenti non "copre" il pacchetto installato quando si avvia Python.
WORKDIR /src
COPY condivisi ./condivisi
COPY retrieval ./retrieval
# condivisi e retrieval prima, perché server_mcp ne dipende.
RUN pip install --no-cache-dir ./condivisi ./retrieval
# Il modello di embedding (~2 GB) si scarica in fase di build: l'avvio non dipende da internet.
ENV RAG_EMBEDDING_CACHE=/modelli
RUN python -c "from retrieval.store import _modello; _modello()"
COPY server_mcp ./server_mcp
RUN pip install --no-cache-dir ./server_mcp

# Catalogo prodotti: "off" (default) lo scarica da Open Food Facts in fase di
# build (serve internet, circa un minuto); "prova" usa i 12 prodotti inventati.
# I dati scaricati restano nell'immagine, non nel repository.
ARG CATALOGO=off
RUN if [ "$CATALOGO" = "off" ]; then \
        python -m server_mcp.acquisizione_off --uscita /src/catalogo.json; \
    elif [ "$CATALOGO" = "prova" ]; then \
        cp /src/server_mcp/dati/catalogo_prova.json /src/catalogo.json; \
    else \
        echo "CATALOGO deve essere off oppure prova, non '$CATALOGO'" && exit 1; \
    fi

WORKDIR /app
# Dati di prova copiati dai sorgenti; catalogo e indice delle linee guida vanno in /dati (volume).
# Un database diverso per ogni catalogo: quello già nel volume non viene ricreato.
ENV DATI_DIR=/src/server_mcp/dati \
    CATALOGO_JSON=/src/catalogo.json \
    CATALOGO_DB=/dati/catalogo_${CATALOGO}.db \
    RAG_PDF_PATH=/src/retrieval/dati/linee_guida_crea_2018.pdf \
    CHROMA_PATH=/dati/chroma \
    PASSAGGIO_MAX_CARATTERI=1200 \
    PYTHONUNBUFFERED=1

EXPOSE 8000
# Al primo avvio indicizza il PDF (circa 30 minuti su CPU); poi l'indice resta nel volume.
HEALTHCHECK --interval=10s --timeout=3s --start-period=1800s --retries=3 \
    CMD python -c "import socket; socket.create_connection(('localhost', 8000), 2)"
CMD ["sh", "-c", "python -m retrieval.ingest --se-vuota && python -m server_mcp.server"]
