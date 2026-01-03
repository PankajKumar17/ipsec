#!/usr/bin/env python3
"""
WSGI Entry Point for Production Deployment
"""

from app import app, socketio

# For Gunicorn with eventlet
if __name__ == '__main__':
    socketio.run(app)
