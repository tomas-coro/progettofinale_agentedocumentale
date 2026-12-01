# Immagine del server MCP. Va costruita dalla radice del repository:
#   docker build -f server_mcp/Dockerfile -t server_mcp .
FROM python:3.12-slim

# I sorgenti stanno in /src; si lavora in /app, così la cartella dei
# sorgenti non "copre" il pacchetto installato quando si avvia Python.
WORKDIR /src
COPY condivisi ./condivisi
COPY server_mcp ./server_mcp
# condivisi prima, perché server_mcp ne dipende.
RUN pip install --no-cache-dir ./condivisi && pip install --no-cache-dir ./server_mcp

WORKDIR /app
# Dati di prova copiati dai sorgenti; il database va in /dati (volume).
ENV DATI_DIR=/src/server_mcp/dati \
    CATALOGO_DB=/dati/catalogo.db \
    PYTHONUNBUFFERED=1

EXPOSE 8000
CMD ["python", "-m", "server_mcp.server"]
