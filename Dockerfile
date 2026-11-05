FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    ARBITER_DATABASE_URL=sqlite:////data/arbiter.db

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY arbiter ./arbiter
COPY scripts ./scripts

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "python scripts/seed.py \"$ARBITER_DATABASE_URL\" && exec python -m uvicorn --factory arbiter.api:create_app --host 0.0.0.0 --port 8000"]
