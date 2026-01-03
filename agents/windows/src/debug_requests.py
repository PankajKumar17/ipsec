
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

url = "http://localhost:8443/health"
print(f"Testing connection to {url}...")

try:
    response = requests.get(url, verify=False, timeout=10)
    print(f"Status: {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
