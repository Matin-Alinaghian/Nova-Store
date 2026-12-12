#!/usr/bin/env bash
# Start MariaDB, prepare the database, then serve the Flask app with gunicorn.
set -euo pipefail

DB_HOST="${DB_HOST:-127.0.0.1}"
DB_USER="${DB_USER:-nova}"
DB_PASSWORD="${DB_PASSWORD:-novapass}"
DB_NAME="${DB_NAME:-ecommerce_db}"
DATA_DIR="${DATA_DIR:-/data}"
PORT="${PORT:-8080}"

# The Flask app reads the same names; give it the resolved values.
export DB_HOST DB_USER DB_PASSWORD DB_NAME

DATADIR="$DATA_DIR/mysql"
SOCKET="/run/mysqld/mysqld.sock"
SQL_ROOT=(mariadb --protocol=socket --socket="$SOCKET" -uroot)

mkdir -p "$DATADIR" /run/mysqld
chown -R mysql:mysql "$DATADIR" /run/mysqld

if [ ! -d "$DATADIR/mysql" ]; then
    echo "[entrypoint] creating MariaDB data directory"
    mariadb-install-db --user=mysql --datadir="$DATADIR" \
        --auth-root-authentication-method=normal --skip-test-db >/dev/null
fi

echo "[entrypoint] starting MariaDB on $DB_HOST"
mariadbd --user=mysql --datadir="$DATADIR" \
    --socket="$SOCKET" --pid-file=/run/mysqld/mysqld.pid \
    --bind-address=127.0.0.1 --port=3306 --skip-name-resolve \
    --innodb-buffer-pool-size=48M --key-buffer-size=8M \
    --performance-schema=OFF --max-connections=40 &

MYSQL_PID=$!

stop_mysql() {
    mariadb-admin --protocol=socket --socket="$SOCKET" -uroot shutdown >/dev/null 2>&1 || true
    kill "$MYSQL_PID" >/dev/null 2>&1 || true
}

for _ in $(seq 1 60); do
    if mariadb-admin --protocol=socket --socket="$SOCKET" -uroot ping >/dev/null 2>&1; then
        break
    fi
    if ! kill -0 "$MYSQL_PID" >/dev/null 2>&1; then
        echo "[entrypoint] MariaDB stopped before it was ready" >&2
        exit 1
    fi
    sleep 1
done

if ! mariadb-admin --protocol=socket --socket="$SOCKET" -uroot ping >/dev/null 2>&1; then
    echo "[entrypoint] MariaDB did not become ready in 60s" >&2
    exit 1
fi

"${SQL_ROOT[@]}" <<SQL
CREATE DATABASE IF NOT EXISTS \`$DB_NAME\` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS '$DB_USER'@'127.0.0.1' IDENTIFIED BY '$DB_PASSWORD';
CREATE USER IF NOT EXISTS '$DB_USER'@'localhost' IDENTIFIED BY '$DB_PASSWORD';
ALTER USER '$DB_USER'@'127.0.0.1' IDENTIFIED BY '$DB_PASSWORD';
ALTER USER '$DB_USER'@'localhost' IDENTIFIED BY '$DB_PASSWORD';
GRANT ALL PRIVILEGES ON \`$DB_NAME\`.* TO '$DB_USER'@'127.0.0.1';
GRANT ALL PRIVILEGES ON \`$DB_NAME\`.* TO '$DB_USER'@'localhost';
FLUSH PRIVILEGES;
SQL

HAVE_PRODUCTS=$("${SQL_ROOT[@]}" -N -B -e \
    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='$DB_NAME' AND table_name='products';")

if [ "$HAVE_PRODUCTS" = "0" ]; then
    echo "[entrypoint] importing database/nova_full.sql"
    # The dump comes from MySQL 8; MariaDB knows the same collation under another name.
    sed 's/utf8mb4_0900_ai_ci/utf8mb4_unicode_ci/g' /app/database/nova_full.sql \
        | "${SQL_ROOT[@]}" "$DB_NAME"
fi

cd /app
# The app creates missing tables and columns on import; done here so a broken
# database stops the start instead of failing on the first request.
python - <<'PY'
import backend.wsgi  # noqa: F401  (runs init_database)
PY

echo "[entrypoint] starting gunicorn on 0.0.0.0:$PORT"
gunicorn --chdir /app -w 1 --threads 8 --timeout 120 \
    -b "0.0.0.0:$PORT" backend.wsgi:application &
APP_PID=$!

on_term() {
    echo "[entrypoint] stopping"
    kill -TERM "$APP_PID" >/dev/null 2>&1 || true
    wait "$APP_PID" >/dev/null 2>&1 || true
    stop_mysql
    exit 0
}
trap on_term TERM INT

wait "$APP_PID"
EXIT_CODE=$?
stop_mysql
exit "$EXIT_CODE"
