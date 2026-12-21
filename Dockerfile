# API image: FastAPI + SQLite. No model weights, no outbound calls in demo mode.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    COPILOT_DB=/data/copilot.db \
    COPILOT_CUSTOMER=ledgerly

WORKDIR /app
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

COPY api/copilot api/copilot
COPY evals evals
COPY config config
COPY fixtures fixtures

RUN useradd --system --uid 10001 copilot && mkdir -p /data && chown copilot /data
USER copilot
WORKDIR /app/api
EXPOSE 8301

HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8301/api/health', timeout=2)"
CMD ["python", "-m", "uvicorn", "copilot.app:app", "--host", "0.0.0.0", "--port", "8301"]
