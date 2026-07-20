FROM python:3.11-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

RUN pip install --no-cache-dir --user gunicorn


FROM python:3.11-slim AS runtime

WORKDIR /app

RUN groupadd -r platform && useradd -r -g platform -d /app -s /bin/false platform

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /root/.local /usr/local

COPY --chown=platform:platform . .

RUN mkdir -p /data/storage /var/log/platform && \
    chown -R platform:platform /data /var/log/platform

USER platform

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--limit-max-requests", "10000", "--timeout-keep-alive", "65"]
