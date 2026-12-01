FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /srv/agente-finto
COPY condivisi /srv/condivisi
COPY agente-finto/pyproject.toml agente-finto/uv.lock ./
RUN uv sync --frozen --no-dev
COPY agente-finto/app ./app
ENV PATH="/srv/agente-finto/.venv/bin:$PATH"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
