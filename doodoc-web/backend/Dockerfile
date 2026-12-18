FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
# runtime deps only (tests are not needed in the image)
RUN grep -v -E '^(pytest|httpx)' requirements.txt > req.runtime.txt && pip install --no-cache-dir -r req.runtime.txt
COPY app ./app
COPY migrations ./migrations
COPY alembic.ini ./
RUN useradd -r -u 10001 app && chown -R app /srv
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
