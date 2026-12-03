# ---- Build Stage ----
FROM python:3.12-slim AS builder

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# ---- Runtime Stage ----
FROM python:3.12-slim

WORKDIR /app

# Copy installed packages
COPY --from=builder /install /usr/local

# Create non-root user
RUN groupadd -r quantlab && useradd -r -g quantlab quantlab

# Create data directories
RUN mkdir -p /app/data/uploads /app/data/parquet && \
    chown -R quantlab:quantlab /app/data

# Copy application code
COPY --chown=quantlab:quantlab . .

USER quantlab

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
