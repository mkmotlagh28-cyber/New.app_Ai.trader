FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend \
    AIGENT_HOST=0.0.0.0 \
    AIGENT_PORT=8765 \
    AIGENT_DATABASE_PATH=/data/aigent.sqlite3

WORKDIR /app
COPY backend/requirements-lock.txt /app/backend/requirements-lock.txt
RUN python -m pip install --no-cache-dir --disable-pip-version-check \
      -r /app/backend/requirements-lock.txt \
    && groupadd --system --gid 10001 aigent \
    && useradd --system --uid 10001 --gid aigent --home-dir /data aigent \
    && mkdir -p /data \
    && chown aigent:aigent /data

COPY backend/ai_trader /app/backend/ai_trader
USER aigent
EXPOSE 8765
CMD ["python", "-m", "ai_trader.server"]
