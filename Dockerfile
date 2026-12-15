FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    RUFF_CACHE_DIR=/tmp/ruff_cache \
    PYTEST_ADDOPTS="-p no:cacheprovider"

# Usuario sin privilegios: la API no necesita ser root.
RUN useradd --create-home --uid 1000 appuser \
    && mkdir /app \
    && chown appuser:appuser /app

WORKDIR /app

# Primero solo las dependencias, para aprovechar la caché de capas de Docker.
# pip se actualiza porque la versión de la imagen base tiene vulnerabilidades conocidas.
COPY pyproject.toml ./
RUN pip install --upgrade pip && pip install ".[dev]"

COPY --chown=appuser:appuser . .

USER appuser

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
