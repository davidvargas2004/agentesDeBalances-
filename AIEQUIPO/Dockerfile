# syntax=docker/dockerfile:1
# AIEQUIPO API — imagen de producción.
#   docker build -t aiequipo-api .
#   docker run --rm -p 8000:8000 --env-file .env aiequipo-api
# Render usa la variable PORT; en local por defecto es 8000.

# ---------- Etapa 1: dependencias (con compiladores, se descarta) ----------
FROM python:3.11-slim AS dependencias

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential \
 && rm -rf /var/lib/apt/lists/*

COPY requirements-prod.txt /tmp/requirements-prod.txt
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --upgrade pip \
 && /opt/venv/bin/pip install -r /tmp/requirements-prod.txt

# ---------- Etapa 2: imagen final, liviana y sin root ----------
FROM python:3.11-slim AS final

LABEL org.opencontainers.image.title="aiequipo-api" \
      org.opencontainers.image.description="Agentes de AIEQUIPO (Guardián, Analizador, Juez, Puente) como API HTTP" \
      org.opencontainers.image.licenses="Proprietary"

ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PORT=8000 \
    AIEQUIPO_ENTORNO=produccion \
    # Caché del modelo de embeddings del puente (se descarga la primera vez que se usa).
    LOCALAPPDATA=/app/.cache \
    HOME=/app

RUN useradd --create-home --home-dir /app --uid 10001 aiequipo
WORKDIR /app

COPY --from=dependencias /opt/venv /opt/venv

# Solo el código que necesita la API (ver .dockerignore: nada de datos, bases ni secretos).
COPY --chown=aiequipo:aiequipo api/        ./api/
COPY --chown=aiequipo:aiequipo analizador/ ./analizador/
COPY --chown=aiequipo:aiequipo guardian/   ./guardian/
COPY --chown=aiequipo:aiequipo juez/       ./juez/
COPY --chown=aiequipo:aiequipo puente/     ./puente/
COPY --chown=aiequipo:aiequipo mcp_ollama/ ./mcp_ollama/
COPY --chown=aiequipo:aiequipo agentes/    ./agentes/

USER aiequipo
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/salud', timeout=4)" || exit 1

# Forma "sh -c" para que ${PORT} se expanda (Render lo asigna).
CMD ["sh", "-c", "exec uvicorn api.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --workers ${WEB_CONCURRENCY:-1}"]
