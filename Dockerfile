# Stage 1: build the React app
FROM node:20-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: the API, which also serves the built app on the same port
FROM python:3.11-slim
WORKDIR /app

# OpenMP runtime used by scikit-learn
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
COPY --from=frontend /build/dist frontend/dist
RUN mkdir -p data/db data/synthetic data/exports logs

EXPOSE 8000

# Seed the demo data only the first time; a mounted data/ volume keeps it afterwards
CMD ["sh", "-c", "[ -f data/db/opportunities.db ] || python scripts/seed_db.py; exec uvicorn backend.main:app --host 0.0.0.0 --port 8000"]
