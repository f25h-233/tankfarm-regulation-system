ARG BASE_IMAGE=python:3.11-slim
FROM ${BASE_IMAGE}

ENV PYTHONUNBUFFERED=1 \
    ARBITER_DATABASE_URL=sqlite:////data/arbiter.db \
    ARBITER_DATA_SOURCE=m3

WORKDIR /app

COPY requirements.txt ./
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN pip install --no-cache-dir -i "$PIP_INDEX_URL" -r requirements.txt

COPY arbiter ./arbiter
COPY scripts ./scripts
COPY docs/m3-*.csv ./docs/

RUN mkdir -p /data
VOLUME ["/data"]
EXPOSE 8000

CMD ["sh", "-c", "if [ \"$ARBITER_DATA_SOURCE\" = \"m3\" ]; then python scripts/import_m3.py \"$ARBITER_DATABASE_URL\"; else python scripts/seed.py \"$ARBITER_DATABASE_URL\"; fi && exec python -m uvicorn --factory arbiter.api:create_app --host 0.0.0.0 --port 8000"]
