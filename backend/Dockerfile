
# ============================================================
# Stage 1: Dependencies
# Python + OS packages + all service requirements + shared code
# ============================================================

FROM python:3.13-slim AS deps

ARG APT_MIRROR=""
ARG PIP_INDEX_URL=https://pypi.org/simple

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.cache/huggingface \
    PORT=8000

# ------------------------------------------------------------
# OS security updates
# Fix CVE-2026-109518 in apt and libapt-pkg7.0
# ------------------------------------------------------------

RUN set -eux; \
    if [ -n "$APT_MIRROR" ]; then \
        sed -i "s#deb.debian.org#$APT_MIRROR#g" \
            /etc/apt/sources.list.d/debian.sources; \
    fi; \
    apt-get -o Acquire::Retries=0 update; \
    apt-get -o Acquire::Retries=0 full-upgrade -y; \
    apt-get -o Acquire::Retries=0 install -y \
        --only-upgrade apt libapt-pkg7.0; \
    apt-get -o Acquire::Retries=0 install -y \
        --no-install-recommends \
        tesseract-ocr \
        poppler-utils \
        curl; \
    apt_version="$(dpkg-query -W -f='${Version}' apt)"; \
    libapt_version="$(dpkg-query -W -f='${Version}' libapt-pkg7.0)"; \
    echo "Installed apt version: ${apt_version}"; \
    echo "Installed libapt-pkg7.0 version: ${libapt_version}"; \
    dpkg --compare-versions "$apt_version" ge "3.0.4"; \
    dpkg --compare-versions "$libapt_version" ge "3.0.4"; \
    rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*

WORKDIR /app

# ------------------------------------------------------------
# Upgrade Python build tools
# ------------------------------------------------------------

RUN pip install --upgrade pip setuptools wheel

# ------------------------------------------------------------
# Install CPU-only PyTorch dependencies
# ------------------------------------------------------------

RUN pip install \
    sympy \
    networkx \
    jinja2 \
    filelock \
    fsspec \
    typing-extensions \
    mpmath \
    markupsafe

RUN pip install \
    --index-url https://download.pytorch.org/whl/cpu \
    torch

# ------------------------------------------------------------
# Copy dependency files
# ------------------------------------------------------------

COPY shared/pyproject.toml shared/pyproject.toml

COPY services/ai-analysis-service/requirements.txt services/ai-analysis-service/requirements.txt
COPY services/authentication-service/requirements.txt services/authentication-service/requirements.txt
COPY services/compliance-agent-service/requirements.txt services/compliance-agent-service/requirements.txt
COPY services/dashboard-service/requirements.txt services/dashboard-service/requirements.txt
COPY services/deployment-framework-service/requirements.txt services/deployment-framework-service/requirements.txt
COPY services/extract-controls-service/requirements.txt services/extract-controls-service/requirements.txt
COPY services/framework-category-service/requirements.txt services/framework-category-service/requirements.txt
COPY services/framework-service/requirements.txt services/framework-service/requirements.txt
COPY services/notification-service/requirements.txt services/notification-service/requirements.txt
COPY services/evidence-collector-service/requirements.txt services/evidence-collector-service/requirements.txt
COPY services/profile-service/requirements.txt services/profile-service/requirements.txt

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

# ------------------------------------------------------------
# Install all service dependencies
# ------------------------------------------------------------

RUN for f in services/*/requirements.txt; do \
        sed '1s/^\xEF\xBB\xBF//' "$f"; \
        echo; \
    done \
    | grep -v '^-e ' > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt \
    && rm /tmp/requirements.txt

# ------------------------------------------------------------
# Install shared package
# ------------------------------------------------------------

COPY shared/ shared/

RUN pip install -e shared

# ------------------------------------------------------------
# Create non-root application user
# ------------------------------------------------------------

RUN useradd --create-home --uid 10001 vora \
    && mkdir -p shared/uploads shared/logs .cache \
    && chown -R vora:vora /app


# ============================================================
# Stage 2: Runtime base
# Shared runtime without pip and wheel
# ============================================================

FROM deps AS runtime-base

ARG APT_CACHE_BUST=1

# Refresh OS security patches without invalidating Stage 1 (PyTorch / pip cache)
RUN echo "apt-refresh=${APT_CACHE_BUST}" >/dev/null \
    && apt-get -o Acquire::Retries=2 update \
    && apt-get -o Acquire::Retries=2 full-upgrade -y \
    && rm -rf /var/lib/apt/lists/* /var/cache/apt/archives/*

RUN pip uninstall -y pip wheel

USER 10001

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["sh", "-c", "curl -fsS http://127.0.0.1:${PORT}/health || exit 1"]

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]


# ============================================================
# Stage 3: Service image
# Only one service's source code is copied
# ============================================================

FROM runtime-base AS service

ARG SERVICE

COPY --chown=10001:10001 services/${SERVICE}/ services/${SERVICE}/

WORKDIR /app/services/${SERVICE}
