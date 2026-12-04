# ---- 1. Build the React frontend ----
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
COPY frontend/ ./
RUN npm run build

# ---- 2. Python API that also serves the built frontend ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AANKDO_DATA_DIR=/tmp/aankdo-data
WORKDIR /app
COPY backend/requirements.lock .
# Exact, tested versions only (see requirements.lock)
RUN pip install --no-cache-dir -r requirements.lock
COPY backend/app ./app
COPY --from=web /web/dist ./static
RUN useradd --create-home aankdo && mkdir -p /tmp/aankdo-data && chown aankdo /tmp/aankdo-data
USER aankdo
EXPOSE 8080
# Cloud Run sets $PORT
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
