# Stage 1: Build Vue 3 production bundle
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI + Uvicorn runtime
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8001 \
    DB_PATH=/app/data/internship.db \
    UPLOAD_ROOT=/app/uploads \
    WORKLOAD_CONFIG_PATH=/app/config/workload_config.yaml \
    FRONTEND_DIST_DIR=/app/frontend/dist

WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --prefer-binary -r /app/backend/requirements.txt

COPY backend/ /app/backend/
COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN mkdir -p /app/data /app/uploads /app/config
EXPOSE 8001

WORKDIR /app/backend
HEALTHCHECK --interval=15s --timeout=5s --retries=3 --start-period=20s \
  CMD curl -fsS http://127.0.0.1:${PORT:-8001}/api/health || exit 1

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8001}"]
