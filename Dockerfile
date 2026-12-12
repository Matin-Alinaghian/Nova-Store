# Nova Store — Flask app + MariaDB in one container for blitz.cloud
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        mariadb-server \
        mariadb-client \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

COPY . /app

# Database files survive restarts when /data is kept by the host.
RUN mkdir -p /data/mysql && chown -R mysql:mysql /data
VOLUME ["/data"]

ENV DB_HOST=127.0.0.1 \
    DB_USER=nova \
    DB_NAME=ecommerce_db \
    DATA_DIR=/data \
    PORT=8080

EXPOSE 8080

CMD ["bash", "/app/docker/entrypoint.sh"]
