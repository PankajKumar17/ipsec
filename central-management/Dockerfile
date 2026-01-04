# Multi-stage Dockerfile for IPsec Central Management Server
# =============================================================

# Stage 1: Builder
FROM python:3.11-slim as builder

WORKDIR /build

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    libpq-dev \
    libssl-dev \
    libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt


# Stage 2: Runtime
FROM python:3.11-slim

LABEL maintainer="Navy IPsec Team"
LABEL description="Unified IPsec Solution - Central Management Server"

# Create app user
RUN groupadd -r ipsec && useradd -r -g ipsec ipsec

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    netcat-traditional \
    && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy Python packages from builder
COPY --from=builder /root/.local /home/ipsec/.local

# Copy application code
COPY --chown=ipsec:ipsec . .

# Create required directories
RUN mkdir -p /var/log/ipsec-server /etc/ipsec/pki/ca && \
    chown -R ipsec:ipsec /var/log/ipsec-server /etc/ipsec

# Set PATH for pip packages
ENV PATH=/home/ipsec/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Create entrypoint script
RUN cat > /app/docker-entrypoint.sh <<'EOF'
#!/bin/bash
set -e

echo "Starting IPsec Central Management Server..."
echo "============================================"

# Wait for PostgreSQL
echo "Waiting for PostgreSQL at ${DB_HOST:-localhost}:${DB_PORT:-5432}..."
timeout=30
while ! nc -z ${DB_HOST:-localhost} ${DB_PORT:-5432}; do
    timeout=$((timeout - 1))
    if [ $timeout -le 0 ]; then
        echo "ERROR: PostgreSQL not available after 30 seconds"
        exit 1
    fi
    sleep 1
done
echo "PostgreSQL is ready!"

# Wait for Redis (optional)
if [ -n "$REDIS_HOST" ]; then
    echo "Waiting for Redis at ${REDIS_HOST}:${REDIS_PORT:-6379}..."
    timeout=15
    while ! nc -z ${REDIS_HOST} ${REDIS_PORT:-6379}; do
        timeout=$((timeout - 1))
        if [ $timeout -le 0 ]; then
            echo "WARNING: Redis not available (continuing anyway)"
            break
        fi
        sleep 1
    done
    [ $timeout -gt 0 ] && echo "Redis is ready!"
fi

# Initialize database if needed
echo "Checking database schema..."
python -c "
from database import db, init_db
from app import app
with app.app_context():
    try:
        init_db()
        print('Database initialized successfully')
    except Exception as e:
        print(f'Database already initialized or error: {e}')
" || echo "WARNING: Database initialization failed (may already exist)"

# Run database migrations if alembic is configured
if [ -d "migrations" ]; then
    echo "Running database migrations..."
    flask db upgrade || echo "WARNING: Migration failed (may not be configured)"
fi

echo ""
echo "Starting application server..."
echo "============================================"

# Execute the command
exec "$@"
EOF

RUN chmod +x /app/docker-entrypoint.sh

# Health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8443/health || exit 1

# Switch to non-root user
USER ipsec

# Expose ports
EXPOSE 8443 9090

# Set entrypoint
ENTRYPOINT ["/app/docker-entrypoint.sh"]

# Default command - use Gunicorn with eventlet for SocketIO support
CMD ["gunicorn", "--worker-class", "eventlet", "-w", "1", \
     "--bind", "0.0.0.0:8443", \
     "--timeout", "120", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "wsgi:app"]
