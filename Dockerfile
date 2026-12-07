# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

ARG INSTALL_SAUDE_DADOS=0
ARG SAUDE_DATA_REPO=vstiago/direitos-br
ARG SAUDE_DATA_TAG=""

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock README.md ./
COPY src ./src

RUN if [ "${INSTALL_SAUDE_DADOS}" = "1" ] || [ "${INSTALL_SAUDE_DADOS}" = "true" ]; then \
      uv sync --frozen --no-dev --no-editable --extra saude-dados; \
    else \
      uv sync --frozen --no-dev --no-editable; \
    fi

RUN set -eu; \
    mkdir -p /app/data; \
    if [ "${INSTALL_SAUDE_DADOS}" = "1" ] || [ "${INSTALL_SAUDE_DADOS}" = "true" ]; then \
      if [ -n "${SAUDE_DATA_TAG}" ]; then \
        /app/.venv/bin/direitos-br data sync saude \
          --repo "${SAUDE_DATA_REPO}" \
          --tag "${SAUDE_DATA_TAG}" \
          --data-dir /app/data/saude; \
      else \
        /app/.venv/bin/direitos-br data sync saude \
          --repo "${SAUDE_DATA_REPO}" \
          --data-dir /app/data/saude; \
      fi; \
      DIREITOS_BR_DATA_DIR=/app/data /app/.venv/bin/direitos-br data status saude --json | \
        /app/.venv/bin/python -c 'import json,sys; d=json.load(sys.stdin); assert d["disponivel"] is True, d; print("Verified saude catalog:", d["snapshot_tag"], d["total_medicamentos_anvisa"], d["total_unidades_cnes"])'; \
    fi; \
    chmod -R a+rX /app/data


FROM python:3.12-slim AS runtime

RUN useradd --create-home --uid 10001 appuser

WORKDIR /app

COPY --from=builder /app/.venv /app/.venv
COPY --from=builder --chown=appuser:appuser /app/data /app/data
COPY web /app/web

ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    DIREITOS_BR_WEB_DIR=/app/web \
    DIREITOS_BR_DATA_DIR=/app/data \
    PORT=8080

USER appuser

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn direitos_br.http_app:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
