"""Test API endpoints"""
import requests

print("Testing visualization endpoint:")
try:
    response = requests.get('http://localhost:8443/api/v1/visualization/tunnels/visualization')
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {e}")

print("\n" + "="*50 + "\n")

print("Testing tunnels endpoint:")
try:
    response = requests.get('http://localhost:8443/api/v1/tunnels')
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
except Exception as e:
    print(f"Error: {e}")
