FROM node:22-bookworm-slim@sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070 AS ui
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim-bookworm@sha256:f0fa218d5b06f9b9235024fa061cde2cb141f726de52134471053d2d9b5324a3 AS base
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 HOME=/tmp
WORKDIR /app
COPY backend/web_api/requirements.txt .
RUN python -m pip install --disable-pip-version-check --no-cache-dir -r requirements.txt && pip check
COPY --from=ui /frontend/dist /frontend/dist
COPY backend/web_api/demo.py ./
USER 1001:1001
CMD ["gunicorn","--bind=0.0.0.0:5000","--workers=1","--threads=2","--timeout=30","demo:app"]

FROM base AS web
USER root
RUN install -d -o 1001 -g 1001 -m 0700 /data /keys
COPY backend/web_api/ /app/
COPY docs/PHASE3.md /docs/PHASE3.md
COPY evaluation/phase3/results/summary.json evaluation/phase3/results/A-test.json evaluation/phase3/results/B-test.json /evaluation/phase3/results/
USER 1001:1001
CMD ["gunicorn","--bind=0.0.0.0:5000","--workers=2","--threads=4","--timeout=35","--graceful-timeout=20","--umask=0077","app:app"]
