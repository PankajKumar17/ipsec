# Central Management Server

The central management server provides a unified REST API and web dashboard for managing IPsec policies across all network devices.

## Features

- RESTful API for device and policy management
- Web-based dashboard for visualization
- Certificate Authority (PKI) management
- Real-time monitoring and alerting
- Multi-tenant support

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Initialize database
flask db upgrade

# Run development server
python app.py

# Run production server
gunicorn -w 4 -b 0.0.0.0:8443 wsgi:app
```

## Configuration

Copy `config.yaml.example` to `config.yaml` and configure:

- Database connection
- PKI settings
- Authentication parameters
- Monitoring endpoints

## API Endpoints

See `/api/v1/docs` for Swagger documentation.
