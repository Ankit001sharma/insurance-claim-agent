# One container: the built web app and the API that serves it. Deploy steps: docs/DEPLOY.md.
#   docker build -t claim-fighter .
#   docker run --rm -p 8080:8080 -e AGENTS_FAKE=1 -e ADMIN_EMAIL=... -e ADMIN_PASSWORD=... \
#     -e SESSION_SECRET=... claim-fighter

# Stage 1: build the web app (frontend/dist)
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: the API, which also serves frontend/dist at /
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PORT=8080
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY backend/ backend/
COPY data/documents.json data/documents.json
# The search index (chunks and embeddings). Build it first: python scripts/build_index.py
COPY data/processed/ data/processed/
COPY --from=web /web/dist frontend/dist
# Run as a normal user; data/app/ (cases) is the only place the app writes.
RUN useradd --create-home --uid 10001 app && mkdir -p data/app && chown app data/app
USER app
EXPOSE 8080
CMD ["sh", "-c", "exec uvicorn backend.api.main:app --host 0.0.0.0 --port ${PORT}"]
