FROM python:3.12-slim

# libgdk-pixbuf2.0-0 renamed to libgdk-pixbuf-2.0-0 in Debian Trixie
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    libffi-dev \
    shared-mime-info \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY . .

# Fix Windows CRLF line endings on all shell scripts
RUN sed -i 's/\r$//' /app/entrypoint.sh && chmod +x /app/entrypoint.sh && \
    sed -i 's/\r$//' /app/celery_entrypoint.sh && chmod +x /app/celery_entrypoint.sh && \
    sed -i 's/\r$//' /app/celerybeat_entrypoint.sh && chmod +x /app/celerybeat_entrypoint.sh

RUN mkdir -p /app/staticfiles /app/mediafiles

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
