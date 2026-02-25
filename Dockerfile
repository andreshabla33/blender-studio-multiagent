# ── Stage 1: Build frontend ────────────────────────────────────
FROM node:20-alpine AS frontend-build

WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ── Stage 2: Python backend + serve frontend ──────────────────
FROM python:3.12-slim

WORKDIR /app

# Instalar dependencias del backend
COPY backend/requirements.txt ./backend/
RUN pip install --no-cache-dir -r backend/requirements.txt

# Copiar blender-agent como dependencia local (editable)
COPY ../blender-agent /app/blender-agent
RUN pip install --no-cache-dir -e /app/blender-agent || true

# Copiar backend
COPY backend/ ./backend/

# Copiar frontend build
COPY --from=frontend-build /app/frontend/dist ./frontend/dist

# Variables de entorno
ENV PYTHONUNBUFFERED=1
ENV BLENDER_HOST=host.docker.internal
ENV BLENDER_PORT=9876

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
