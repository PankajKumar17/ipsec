# Docker Deployment Guide

## Quick Start

### 1. Build and Run with Docker Compose

```bash
# Copy environment template
cp .env.example .env

# Edit .env and update passwords and secrets
nano .env

# Build and start all services
docker-compose up -d

# View logs
docker-compose logs -f management-server

# Check status
docker-compose ps
```

The dashboard will be available at `http://localhost:8443`

### 2. Build Docker Image Only

```bash
cd central-management

# Build image
docker build -t ipsec-management:latest .

# Run standalone (requires external PostgreSQL and Redis)
docker run -d \
  --name ipsec-management \
  -p 8443:8443 \
  -e DATABASE_URL=postgresql://user:pass@host:5432/db \
  -e REDIS_URL=redis://host:6379/0 \
  -e SECRET_KEY=your-secret-key \
  -e JWT_SECRET_KEY=your-jwt-secret \
  ipsec-management:latest
```

## Architecture

The Docker Compose setup includes:

- **management-server**: Flask application (port 8443, 9090)
- **postgres**: PostgreSQL 15 database (port 5433)
- **redis**: Redis cache and message broker (port 6379)
- **celery-worker**: Background task processor
- **celery-beat**: Task scheduler

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_DB` | ipsec_central | Database name |
| `POSTGRES_USER` | postgres | Database user |
| `POSTGRES_PASSWORD` | pineox5378 | Database password |
| `POSTGRES_PORT` | 5433 | External PostgreSQL port |
| `REDIS_PORT` | 6379 | External Redis port |
| `SERVER_PORT` | 8443 | Dashboard port |
| `PROMETHEUS_PORT` | 9090 | Metrics port |
| `SECRET_KEY` | (required) | Flask secret key |
| `JWT_SECRET_KEY` | (required) | JWT signing key |
| `FLASK_ENV` | production | Flask environment |
| `LOG_LEVEL` | INFO | Logging level |

### Volume Mounts

- `postgres_data`: PostgreSQL database files
- `redis_data`: Redis persistence
- `server_logs`: Application logs
- `pki_data`: PKI certificates and keys

## Management Commands

```bash
# Start services
docker-compose up -d

# Stop services
docker-compose stop

# Restart a service
docker-compose restart management-server

# View logs
docker-compose logs -f [service-name]

# Execute commands in container
docker-compose exec management-server bash

# Initialize database manually
docker-compose exec management-server python -c "
from database import init_db
from app import app
with app.app_context():
    init_db()
"

# Create admin user
docker-compose exec management-server python -c "
from models.user import User
from database import db
from app import app
with app.app_context():
    admin = User(
        username='admin',
        email='admin@example.com',
        role='admin'
    )
    admin.set_password('admin123')
    db.session.add(admin)
    db.session.commit()
    print('Admin user created')
"

# Run database migrations
docker-compose exec management-server flask db upgrade

# Check service health
curl http://localhost:8443/health
```

## Database Management

### Backup Database

```bash
# Backup to file
docker-compose exec postgres pg_dump -U postgres ipsec_central > backup.sql

# Backup with compression
docker-compose exec postgres pg_dump -U postgres ipsec_central | gzip > backup.sql.gz
```

### Restore Database

```bash
# Restore from file
cat backup.sql | docker-compose exec -T postgres psql -U postgres ipsec_central

# Restore from compressed
gunzip -c backup.sql.gz | docker-compose exec -T postgres psql -U postgres ipsec_central
```

### Connect to Database

```bash
# Using psql
docker-compose exec postgres psql -U postgres -d ipsec_central

# Or from host (if port exposed)
psql -h localhost -p 5433 -U postgres -d ipsec_central
```

## Monitoring

### Health Checks

```bash
# Application health
curl http://localhost:8443/health

# Prometheus metrics
curl http://localhost:9090/metrics

# Check container health
docker-compose ps
```

### Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f management-server

# Last 100 lines
docker-compose logs --tail=100 management-server

# Application logs (inside container)
docker-compose exec management-server tail -f /var/log/ipsec-server/app.log
```

## Troubleshooting

### Database Connection Issues

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check PostgreSQL logs
docker-compose logs postgres

# Verify connection from app container
docker-compose exec management-server nc -zv postgres 5432
```

### Redis Connection Issues

```bash
# Check Redis is running
docker-compose ps redis

# Test Redis connection
docker-compose exec redis redis-cli ping
```

### Application Errors

```bash
# View detailed logs
docker-compose logs -f management-server

# Check application status
docker-compose exec management-server ps aux

# Restart application
docker-compose restart management-server
```

### Port Conflicts

If ports are already in use:

```bash
# Edit .env file and change ports
POSTGRES_PORT=5434
SERVER_PORT=8444
REDIS_PORT=6380

# Restart services
docker-compose down
docker-compose up -d
```

## Production Deployment

### Security Best Practices

1. **Change default passwords** in `.env`:
   ```bash
   POSTGRES_PASSWORD=$(openssl rand -hex 32)
   SECRET_KEY=$(openssl rand -hex 32)
   JWT_SECRET_KEY=$(openssl rand -hex 32)
   ```

2. **Enable SSL** by mounting certificates:
   ```yaml
   volumes:
     - ./certs/server.crt:/etc/ipsec/server-cert.pem:ro
     - ./certs/server.key:/etc/ipsec/server-key.pem:ro
   ```

3. **Use secrets management** (Docker Swarm/Kubernetes):
   ```bash
   docker secret create postgres_password password.txt
   ```

4. **Limit container resources**:
   ```yaml
   deploy:
     resources:
       limits:
         cpus: '2'
         memory: 2G
   ```

5. **Enable firewall rules** to restrict access

### Scaling

```bash
# Scale celery workers
docker-compose up -d --scale celery-worker=3

# Check worker status
docker-compose exec celery-worker celery -A services.celery_app inspect active
```

### Updates

```bash
# Pull latest code
git pull

# Rebuild images
docker-compose build --no-cache

# Restart with new images
docker-compose down
docker-compose up -d

# Or rolling update
docker-compose up -d --no-deps --build management-server
```

## Development Mode

For development with hot-reload:

```bash
# Use docker-compose.dev.yml
docker-compose -f docker-compose.yml -f docker-compose.dev.yml up

# Or run Flask dev server
docker-compose exec management-server flask run --host=0.0.0.0 --port=8443 --debug
```

## Network Configuration

Containers communicate on `ipsec-network` (172.20.0.0/16):

- postgres: 172.20.0.2:5432
- redis: 172.20.0.3:6379
- management-server: 172.20.0.4:8443

Agents can connect from outside using host ports (5433, 6379, 8443).
