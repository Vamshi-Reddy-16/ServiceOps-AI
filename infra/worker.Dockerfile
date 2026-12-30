FROM python:3.12-slim
WORKDIR /app
COPY requirements-optimization.lock /app/requirements-optimization.lock
COPY pyproject.toml /app/pyproject.toml
COPY backend /app/backend
RUN pip install --no-cache-dir -r requirements-optimization.lock && pip install --no-cache-dir -e . --no-deps
ENV PYTHONPATH=/app/backend
