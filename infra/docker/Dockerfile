FROM python:3.11-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY src ./src

FROM base AS runtime
RUN pip install --no-cache-dir . && useradd --create-home --uid 10001 tyrecliff
USER tyrecliff
ENTRYPOINT ["tyrecliff"]
CMD ["smoke"]

FROM base AS checks
RUN pip install --no-cache-dir ".[dev]" && useradd --create-home --uid 10001 tyrecliff
COPY tests ./tests
USER tyrecliff
CMD ["sh", "-c", "ruff check --no-cache . && ruff format --check --no-cache . && pytest -p no:cacheprovider"]

FROM base AS ingest
RUN pip install --no-cache-dir ".[ingest]" \
    && useradd --create-home --uid 10001 tyrecliff \
    && mkdir /data \
    && chown tyrecliff:tyrecliff /data
USER tyrecliff
ENTRYPOINT ["tyrecliff", "collect", "--data-dir", "/data"]

FROM base AS analysis
RUN pip install --no-cache-dir ".[models]" && useradd --create-home --uid 10001 tyrecliff
WORKDIR /workspace
USER tyrecliff
ENTRYPOINT ["tyrecliff"]

FROM base AS frontend
RUN pip install --no-cache-dir ".[frontend]" && useradd --create-home --uid 10001 tyrecliff
USER tyrecliff
EXPOSE 8501
ENTRYPOINT ["streamlit", "run", "src/tyrecliff/frontend/app.py", "--server.port", "8501", "--server.address", "0.0.0.0", "--server.headless", "true"]
