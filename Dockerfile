FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    CODE_RUNNER=disabled TRUST_PROXY=true SESSION_COOKIE_SECURE=true

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
RUN useradd --create-home prepiq && mkdir -p instance && chown -R prepiq instance
USER prepiq

EXPOSE 8000
# One worker keeps the in-memory rate limiter accurate; threads provide concurrency.
CMD ["sh", "-c", "gunicorn --workers 1 --threads 8 --timeout 120 --bind 0.0.0.0:${PORT:-8000} wsgi:app"]
