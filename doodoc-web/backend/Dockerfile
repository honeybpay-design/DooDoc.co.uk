# Build context is doodoc-web/ (so the web app and API ship in one image):
#   docker build -f backend/Dockerfile .
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build && npm test

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt .
# runtime deps only (tests are not needed in the image)
RUN grep -v -E '^(pytest|httpx)' requirements.txt > req.runtime.txt && pip install --no-cache-dir -r req.runtime.txt
COPY backend/app ./app
COPY backend/migrations ./migrations
COPY backend/alembic.ini ./
COPY --from=web /web/dist ./app/static
RUN useradd -r -u 10001 app && chown -R app /srv
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
