import requests
import subprocess
import time
import os
import sys

# Configuration
# In a real deployment, these might be loaded from a local config file or env vars
CENTRAL_SERVER_URL = os.environ.get("CENTRAL_SERVER_URL", "http://localhost:8443/api/v1/devices")
DEVICE_ID = os.environ.get("DEVICE_ID", "linux-server-1") 
CONFIG_PATH = "/etc/swanctl/conf.d/managed_tunnels.conf"

def apply_config(new_config_text):
    # 1. Save to file
    # Ensure directory exists
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    
    with open(CONFIG_PATH, "w") as f:
        f.write(new_config_text)
    
    # 2. Reload StrongSwan (Zero downtime)
    try:
        subprocess.run(["sudo", "swanctl", "--load-all"], check=True)
        print("✅ Configuration applied and tunnels reloaded.")
    except subprocess.CalledProcessError as e:
        print(f"❌ Error reloading strongswan: {e}")

def report_status():
    try:
        # Check status using swanctl
        result = subprocess.run(["sudo", "swanctl", "--list-sas"], capture_output=True, text=True)
        status = "CONNECTED" if "ESTABLISHED" in result.stdout else "DISCONNECTED"
        
        # Send to server
        url = f"{CENTRAL_SERVER_URL}/status"
        requests.post(url, json={"id": DEVICE_ID, "status": status}, verify=False)
        # print(f"📡 Reported status: {status}")
    except Exception as e:
        print(f"❌ Error reporting status: {e}")

def main():
    print(f"🚀 Starting Linux Agent Daemon for device {DEVICE_ID}")
    print(f"📡 Polling {CENTRAL_SERVER_URL}/{DEVICE_ID}/config")
    
    while True:
        try:
            # 1. Poll for config
            url = f"{CENTRAL_SERVER_URL}/{DEVICE_ID}/config"
            response = requests.get(url, verify=False) # Disable SSL verify for dev/self-signed
            
            if response.status_code == 200:
                current_config = ""
                try:
                    with open(CONFIG_PATH, "r") as f:
                        current_config = f.read()
                except FileNotFoundError:
                    pass

                new_config = response.json().get("config_text")
                
                # Only apply if something changed and config is not empty
                if new_config and new_config.strip() != current_config.strip():
                    print("🔄 New configuration detected from Admin UI...")
                    apply_config(new_config)
                else:
                    # print(".. no changes")
                    pass
            else:
                print(f"⚠️ Server returned {response.status_code}: {response.text}")
            
            # 2. Report Status
            report_status()
            
        except Exception as e:
            print(f"❌ Error polling server: {e}")
        
        time.sleep(10) # Check every 10 seconds

if __name__ == "__main__":
    main()
