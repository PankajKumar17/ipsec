#!/usr/bin/env python3
"""Test devices API to verify frontend integration."""

import requests
import json

base_url = 'http://127.0.0.1:8443'

print('Testing Devices API...\n')

# Test 1: Get all devices
print('1. GET /api/v1/devices')
response = requests.get(f'{base_url}/api/v1/devices')
print(f'   Status: {response.status_code}')
data = response.json()
print(f'   Total devices: {data.get("total", 0)}')
if data.get('devices'):
    print(f'   First device: {data["devices"][0]["name"]} ({data["devices"][0]["os_type"]})')
print()

# Test 2: Test device registration
print('2. POST /api/v1/devices (Register new device)')
new_device = {
    'name': 'TestDevice-UI',
    'hostname': 'TestDevice-UI',
    'ip_address': '192.168.100.50',
    'os_type': 'windows',
    'description': 'UI integration test'
}
response = requests.post(f'{base_url}/api/v1/devices', json=new_device)
print(f'   Status: {response.status_code}')
result = response.json()
print(f'   Result: {result.get("status")}')
if result.get('device'):
    device_id = result['device']['id']
    print(f'   Device ID: {device_id}')
    
    # Test 3: Get specific device
    print(f'\n3. GET /api/v1/devices/{device_id}')
    response = requests.get(f'{base_url}/api/v1/devices/{device_id}')
    print(f'   Status: {response.status_code}')
    device_data = response.json()
    print(f'   Device: {device_data.get("device", {}).get("name")}')
    
    # Test 4: Delete device
    print(f'\n4. DELETE /api/v1/devices/{device_id}')
    response = requests.delete(f'{base_url}/api/v1/devices/{device_id}')
    print(f'   Status: {response.status_code}')
    print(f'   Result: {response.json().get("status")}')

print('\n✓ Devices API tests complete')
