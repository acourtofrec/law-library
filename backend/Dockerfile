# Backend + worker image (FastAPI, SQLAlchemy, Alembic)
FROM python:3.12-slim-bookworm AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Runtime libraries for PDF/OCR work in later stages
RUN apt-get update \
 && apt-get install -y --no-install-recommends libpq5 curl tesseract-ocr tesseract-ocr-eng \
 && rm -rf /var/lib/apt/lists/*

# Same UID/GID as the host user (rootless Docker) — no chown at runtime
RUN groupadd --gid 1000 app && useradd --uid 1000 --gid 1000 --create-home app

WORKDIR /srv
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY --chown=1000:1000 alembic.ini .
COPY --chown=1000:1000 alembic ./alembic
COPY --chown=1000:1000 app ./app

USER 1000:1000
EXPOSE 8000
# Exec form so SIGTERM reaches the Python process for a clean 15 s shutdown
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
