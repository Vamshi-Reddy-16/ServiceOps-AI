FROM python:3.12-alpine3.22@sha256:a190708a2dec1bd18b1decb539f8e8f5407abaa9bf39cacda583f7f8c11db322 AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend
RUN addgroup --system serviceops && adduser --system --ingroup serviceops serviceops
WORKDIR /app
RUN apk upgrade --no-cache
COPY requirements.runtime.lock /tmp/requirements.runtime.lock
RUN pip install --no-cache-dir -r /tmp/requirements.runtime.lock
COPY pyproject.toml README.md ./
COPY alembic.ini ./
COPY backend ./backend
COPY docs ./docs
RUN pip install --no-cache-dir --no-deps -e .
USER serviceops
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=5s --retries=6 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=3)"
CMD ["uvicorn", "serviceops_api.main:app", "--host", "0.0.0.0", "--port", "8000"]
