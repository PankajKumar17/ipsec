#!/usr/bin/env python3
"""
Unified IPsec Solution - Central Management Server
Main Application Entry Point
"""

import os
import sys
import logging
from datetime import timedelta

import yaml
from flask import Flask, jsonify, render_template, send_from_directory
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_socketio import SocketIO
from prometheus_client import make_wsgi_app
from werkzeug.middleware.dispatcher import DispatcherMiddleware

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from database import db, init_db
from api import auth, devices, policies, certificates, monitoring, tunnels
from utils.logger import setup_logging

# Initialize Flask app
app = Flask(__name__, 
            template_folder='templates',
            static_folder='static')

# Load configuration
def load_config():
    """Load configuration from YAML file."""
    config_path = os.environ.get('CONFIG_PATH', 
                                  os.path.join(os.path.dirname(__file__), 'config.yaml'))
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)

config = load_config()

# Flask Configuration
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', config['security']['secret_key'])
app.config['JWT_SECRET_KEY'] = os.environ.get('JWT_SECRET_KEY', config['security']['jwt_secret_key'])
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(seconds=config['security']['jwt_access_token_expires'])
app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(seconds=config['security']['jwt_refresh_token_expires'])

# Database Configuration
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', config['database']['url'])
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SQLALCHEMY_POOL_SIZE'] = config['database']['pool_size']
app.config['SQLALCHEMY_MAX_OVERFLOW'] = config['database']['max_overflow']

# Store config in app
app.config['IPSEC_CONFIG'] = config

# Initialize extensions
CORS(app, resources={r"/api/*": {"origins": "*"}})
jwt = JWTManager(app)

# Create a minimal socketio instance with threading async_mode
socketio = SocketIO(app, cors_allowed_origins="*", logger=False, engineio_logger=False, async_mode='threading')

# Setup logging
setup_logging(config.get('logging', {}))
logger = logging.getLogger(__name__)

# Initialize database
init_db(app)

# Register API blueprints
app.register_blueprint(auth.bp, url_prefix='/api/v1/auth')
app.register_blueprint(devices.bp, url_prefix='/api/v1/devices')
app.register_blueprint(policies.bp, url_prefix='/api/v1/policies')
app.register_blueprint(certificates.bp, url_prefix='/api/v1/certificates')
app.register_blueprint(monitoring.bp, url_prefix='/api/v1/monitoring')
app.register_blueprint(tunnels.bp, url_prefix='/api/v1/tunnels')

# Import visualization blueprint
from api import visualization
app.register_blueprint(visualization.bp, url_prefix='/api/v1/visualization')

# Web UI routes
@app.route('/')
def index():
    """Serve the main dashboard."""
    return render_template('dashboard.html')

@app.route('/login')
def login_page():
    """Serve the login page."""
    return render_template('login.html')

@app.route('/old')
def old_index():
    """Serve the old web UI."""
    return render_template('index.html')

@app.route('/favicon.ico')
def favicon():
    """Serve favicon."""
    return send_from_directory(os.path.join(app.root_path, 'static'),
                               'favicon.ico', mimetype='image/vnd.microsoft.icon')

# Add Prometheus metrics endpoint
app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {
    '/metrics': make_wsgi_app()
})

# JWT error handlers
@jwt.expired_token_loader
def expired_token_callback(jwt_header, jwt_payload):
    return jsonify({
        'status': 'error',
        'message': 'Token has expired',
        'error': 'token_expired'
    }), 401

@jwt.invalid_token_loader
def invalid_token_callback(error):
    return jsonify({
        'status': 'error',
        'message': 'Invalid token',
        'error': 'invalid_token'
    }), 401

@jwt.unauthorized_loader
def unauthorized_callback(error):
    return jsonify({
        'status': 'error',
        'message': 'Missing authorization token',
        'error': 'authorization_required'
    }), 401

# Health check endpoint
@app.route('/health')
def health_check():
    """Health check endpoint for load balancers and monitoring."""
    return jsonify({
        'status': 'healthy',
        'service': 'unified-ipsec-central-server',
        'version': '1.0.0'
    })

# API documentation endpoint
@app.route('/api/v1/docs')
def api_docs():
    """API documentation endpoint."""
    return jsonify({
        'title': 'Unified IPsec Solution API',
        'version': '1.0.0',
        'description': 'Central management API for cross-platform IPsec solution',
        'endpoints': {
            'authentication': {
                'POST /api/v1/auth/login': 'Authenticate user and get JWT token',
                'POST /api/v1/auth/refresh': 'Refresh access token',
                'POST /api/v1/auth/logout': 'Invalidate token',
                'GET /api/v1/auth/me': 'Get current user info'
            },
            'devices': {
                'GET /api/v1/devices': 'List all devices',
                'POST /api/v1/devices': 'Register new device',
                'GET /api/v1/devices/<id>': 'Get device details',
                'PUT /api/v1/devices/<id>': 'Update device',
                'DELETE /api/v1/devices/<id>': 'Remove device',
                'GET /api/v1/devices/<id>/status': 'Get device status',
                'POST /api/v1/devices/<id>/sync': 'Sync device configuration'
            },
            'policies': {
                'GET /api/v1/policies': 'List all policies',
                'POST /api/v1/policies': 'Create new policy',
                'GET /api/v1/policies/<id>': 'Get policy details',
                'PUT /api/v1/policies/<id>': 'Update policy',
                'DELETE /api/v1/policies/<id>': 'Delete policy',
                'POST /api/v1/policies/<id>/apply': 'Apply policy to devices',
                'POST /api/v1/policies/translate': 'Translate policy for specific OS'
            },
            'certificates': {
                'GET /api/v1/certificates': 'List all certificates',
                'POST /api/v1/certificates/generate': 'Generate new certificate',
                'GET /api/v1/certificates/<id>': 'Get certificate details',
                'DELETE /api/v1/certificates/<id>/revoke': 'Revoke certificate',
                'GET /api/v1/certificates/ca': 'Get CA certificate',
                'GET /api/v1/certificates/crl': 'Get certificate revocation list'
            },
            'tunnels': {
                'GET /api/v1/tunnels': 'List all tunnels',
                'GET /api/v1/tunnels/<id>': 'Get tunnel details',
                'GET /api/v1/tunnels/<id>/status': 'Get tunnel status',
                'POST /api/v1/tunnels/<id>/restart': 'Restart tunnel',
                'GET /api/v1/tunnels/topology': 'Get tunnel topology'
            },
            'monitoring': {
                'GET /api/v1/monitoring/dashboard': 'Get dashboard data',
                'GET /api/v1/monitoring/alerts': 'Get active alerts',
                'GET /api/v1/monitoring/metrics': 'Get performance metrics',
                'GET /api/v1/monitoring/logs': 'Get system logs'
            }
        }
    })

# WebSocket events for real-time updates
@socketio.on('connect')
def handle_connect():
    """Handle client connection."""
    logger.info('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection."""
    logger.info('Client disconnected')

@socketio.on('subscribe_device')
def handle_subscribe_device(data):
    """Subscribe to device updates."""
    device_id = data.get('device_id')
    if device_id:
        from flask_socketio import join_room
        join_room(f'device_{device_id}')
        logger.info(f'Client subscribed to device {device_id}')

@socketio.on('subscribe_tunnel')
def handle_subscribe_tunnel(data):
    """Subscribe to tunnel updates."""
    tunnel_id = data.get('tunnel_id')
    if tunnel_id:
        from flask_socketio import join_room
        join_room(f'tunnel_{tunnel_id}')
        logger.info(f'Client subscribed to tunnel {tunnel_id}')

def run_server():
    """Run the development server."""
    host = config['server']['host']
    port = config['server']['port']
    debug = config['server']['debug']
    
    logger.info(f'Starting server on {host}:{port}')
    
    # For development - use socketio.run for proper WebSocket support
    try:
        socketio.run(app, host=host, port=port, debug=debug, allow_unsafe_werkzeug=True)
    except Exception as e:
        logger.error(f"Failed to start server: {e}", exc_info=True)
        raise

if __name__ == '__main__':
    run_server()
