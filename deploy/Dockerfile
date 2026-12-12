FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH=/opt/venv/bin:$PATH

COPY --from=ghcr.io/astral-sh/uv:0.12.5 /uv /usr/local/bin/uv

WORKDIR /app
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --frozen --no-dev --no-install-project && rm -rf /root/.cache

COPY nyata ./nyata
COPY config ./config
COPY bench/seeded ./bench/seeded
COPY demo/replay ./demo/replay
COPY docs/deck.pdf ./docs/deck.pdf

RUN useradd --system --uid 10001 --home /app nyata && mkdir -p /app/state && chown nyata /app/state
USER nyata

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "nyata.app:app", "--host", "0.0.0.0", "--port", "8000"]
