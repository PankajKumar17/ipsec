#!/usr/bin/env python3
"""Simple test to verify device model works with database."""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask
import yaml

# Load configuration
with open('config.yaml', 'r') as f:
    config = yaml.safe_load(f)

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = config['database']['url']
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

from database import db

db.init_app(app)

with app.app_context():
    from models.device import Device
    
    print('Querying devices...')
    devices = Device.query.all()
    print(f'Found {len(devices)} devices')
    
    for d in devices[:5]:
        print(f'  - {d.name}: os_type={d.os_type}, status={d.status}')
    
    print('\n✓ Device model works correctly with PostgreSQL!')
