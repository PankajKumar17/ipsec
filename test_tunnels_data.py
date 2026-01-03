"""Check what tunnels data looks like"""
import requests

response = requests.get('http://localhost:8443/api/v1/tunnels')
data = response.json()

print("Tunnels data:\n")
for tunnel in data['tunnels']:
    print(f"Tunnel: {tunnel['name']}")
    print(f"  Local: {tunnel['local_address']}")
    print(f"  Remote: {tunnel['remote_gateway']}")
    print(f"  State: {tunnel['ike_state']}")
    print()

print("\nDevices data:\n")
response = requests.get('http://localhost:8443/api/v1/devices')
data = response.json()
for device in data['devices']:
    print(f"Device: {device['hostname']}")
    print(f"  IP: {device['ip_address']}")
    print(f"  Status: {device['status']}")
    print()
