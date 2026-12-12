FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8000

WORKDIR /app

# Upgrade system packages to patch OS vulnerabilities
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
# The base image ships older pip/setuptools (and their vendored libs) with known CVEs
RUN pip install --upgrade pip setuptools wheel \
    && pip install -r requirements.txt

COPY main.py .

RUN useradd --create-home --uid 10001 gateway \
    && mkdir -p logs \
    && chown -R gateway:gateway /app
USER 10001

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/health', timeout=4)"]

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT}"]

# Deployed image. pip is only needed at build time and vendors libraries
# (msgpack, ...) with known CVEs, so it is removed.
FROM base AS runtime
USER 0
RUN pip uninstall -y pip wheel
USER 10001
