# Immagine del servizio agente. Va costruita dalla radice del repository:
#   docker build -f agente/Dockerfile -t agente .
FROM python:3.12-slim

# I sorgenti stanno in /src; si lavora in /app, così la cartella dei
# sorgenti non "copre" il pacchetto installato quando si avvia Python.
WORKDIR /src
COPY condivisi ./condivisi
COPY agente ./agente
# condivisi prima, perché agente ne dipende.
RUN pip install --no-cache-dir ./condivisi && pip install --no-cache-dir ./agente

WORKDIR /app
ENV PYTHONUNBUFFERED=1

EXPOSE 8001
CMD ["uvicorn", "agente.api:app", "--host", "0.0.0.0", "--port", "8001"]
