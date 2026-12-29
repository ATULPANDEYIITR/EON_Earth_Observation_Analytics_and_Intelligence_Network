FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EON_HOST=0.0.0.0 \
    EON_PORT=8000 \
    EON_DATA_PATH=/app/.data/observations.json

WORKDIR /app

RUN groupadd --system --gid 10001 eon \
    && useradd --system --uid 10001 --gid eon --home-dir /app eon \
    && mkdir -p /app/.data \
    && chown -R eon:eon /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt

COPY --chown=eon:eon . .
USER eon:eon

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/ready', timeout=3)" || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
