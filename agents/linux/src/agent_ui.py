#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import subprocess
import threading
import time
import re
import os
import sys
import json
import urllib.request
import urllib.error
import uuid

def get_local_ip():
    """Get the actual network IP address (not link-local)."""
    try:
        # Try to get IP by connecting to an external address (doesn't actually send data)
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        
        # Filter out link-local addresses (169.254.x.x)
        if not ip.startswith("169.254."):
            return ip
    except:
        pass
    
    # Fallback: parse ip addr output
    try:
        result = subprocess.run(["ip", "addr"], capture_output=True, text=True)
        for line in result.stdout.split('\n'):
            if 'inet ' in line and 'scope global' in line:
                ip = line.strip().split()[1].split('/')[0]
                if not ip.startswith("169.254.") and not ip.startswith("127."):
                    return ip
    except:
        pass
    
    return "127.0.0.1"  # Ultimate fallback

def get_device_id():
    """Get or generate a persistent Device ID."""
    # 1. Check Environment Variable
    if "DEVICE_ID" in os.environ:
        return os.environ["DEVICE_ID"]
        
    # 2. Check local file in script directory
    script_dir = os.path.dirname(os.path.abspath(__file__))
    id_file = os.path.join(script_dir, "device_id.txt")
    
    if os.path.exists(id_file):
        try:
            with open(id_file, 'r') as f:
                content = f.read().strip()
                if content: return content
        except:
            pass

    # 3. Try to use /etc/machine-id for consistency across runs
    if os.path.exists("/etc/machine-id"):
        try:
            with open("/etc/machine-id", 'r') as f:
                return f.read().strip()
        except:
            pass

    # 4. Generate new UUID and save it
    new_id = str(uuid.uuid4())
    try:
        with open(id_file, 'w') as f:
            f.write(new_id)
        print(f"Generated and saved new Device ID: {new_id}")
    except Exception as e:
        print(f"Warning: Could not save device ID to file: {e}")
        
    return new_id

# Configuration
SWANCTL_CONF = "/etc/swanctl/swanctl.conf"
MANAGED_CONFIG_PATH = "/etc/swanctl/conf.d/managed_tunnels.conf"
CENTRAL_SERVER_URL = "http://10.221.108.1:8443/api/v1/devices"
DEVICE_ID = get_device_id()
print(f"Active Device ID: {DEVICE_ID}") 

class LinuxAgentApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title(f"StrongSwan IPsec Agent (Linux) - {DEVICE_ID}")
        self.geometry("900x700")
        
        # Set style
        self.style = ttk.Style()
        self.style.theme_use('clam')

        # Detect Service Name
        self.service_name = self.detect_service_name()
        print(f"Using service name: {self.service_name}")
        
        # Create Tab Control
        self.tab_control = ttk.Notebook(self)
        
        self.tab_dashboard = ttk.Frame(self.tab_control)
        self.tab_config = ttk.Frame(self.tab_control)
        self.tab_logs = ttk.Frame(self.tab_control)
        self.tab_diagnostics = ttk.Frame(self.tab_control)
        
        self.tab_control.add(self.tab_dashboard, text='Dashboard')
        self.tab_control.add(self.tab_config, text='Configuration')
        self.tab_control.add(self.tab_logs, text='Logs')
        self.tab_control.add(self.tab_diagnostics, text='Diagnostics')
        
        self.tab_control.pack(expand=1, fill="both")
        
        # Initialize Tabs
        self.init_dashboard()
        self.init_config()
        self.init_logs()
        self.init_diagnostics()
        
        # Register device with server
        self.register_device()
        
        # Auto-create tunnels with other devices after registration
        self.after(3000, self.auto_create_tunnels)  # Wait 3 seconds for registration to complete
        
        # Start Auto-Refresh Loops
        self.start_auto_refresh()

    def detect_service_name(self):
        """Detect the correct systemd service name for StrongSwan."""
        possible_names = ["strongswan-starter", "strongswan", "ipsec"]
        
        # First check if any are active
        for name in possible_names:
            stdout, _, code = self.run_command(f"systemctl is-active {name}")
            if code == 0 and stdout == "active":
                return name
                
        # If none active, check if any exist (loaded)
        for name in possible_names:
            stdout, _, code = self.run_command(f"systemctl list-units --all -t service --full --no-legend {name}.service")
            if code == 0 and stdout.strip():
                return name
                
        return "strongswan" # Default fallback

    def run_command(self, command):
        """Run a shell command and return output."""
        try:
            result = subprocess.run(
                command, 
                shell=True, 
                check=False, 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE,
                text=True
            )
            return result.stdout.strip(), result.stderr.strip(), result.returncode
        except Exception as e:
            return "", str(e), -1

    # ==========================================
    # Tab 1: Dashboard
    # ==========================================
    def init_dashboard(self):
        # Status Frame
        status_frame = ttk.LabelFrame(self.tab_dashboard, text="Service Status", padding=10)
        status_frame.pack(fill="x", padx=10, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Checking...", font=("Helvetica", 12, "bold"))
        self.status_label.pack(side="left", padx=5)
        
        # Controls Frame
        control_frame = ttk.Frame(status_frame)
        control_frame.pack(side="right")
        
        ttk.Button(control_frame, text="Start Service", command=self.start_service).pack(side="left", padx=2)
        ttk.Button(control_frame, text="Stop Service", command=self.stop_service).pack(side="left", padx=2)
        ttk.Button(control_frame, text="Restart Service", command=self.restart_service).pack(side="left", padx=2)
        ttk.Button(control_frame, text="Sync with Central", command=self.sync_with_server).pack(side="left", padx=10)
        
        # Tunnels Frame
        tunnels_frame = ttk.LabelFrame(self.tab_dashboard, text="Active Tunnels", padding=10)
        tunnels_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        columns = ("connection", "remote_ip", "virtual_ip", "bytes_in", "bytes_out")
        self.tree = ttk.Treeview(tunnels_frame, columns=columns, show="headings")
        
        self.tree.heading("connection", text="Connection Name")
        self.tree.heading("remote_ip", text="Remote IP")
        self.tree.heading("virtual_ip", text="Virtual IP/Local TS")
        self.tree.heading("bytes_in", text="Bytes In")
        self.tree.heading("bytes_out", text="Bytes Out")
        
        self.tree.column("connection", width=150)
        self.tree.column("remote_ip", width=120)
        self.tree.column("virtual_ip", width=120)
        self.tree.column("bytes_in", width=100)
        self.tree.column("bytes_out", width=100)
        
        scrollbar = ttk.Scrollbar(tunnels_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Refresh Button
        ttk.Button(self.tab_dashboard, text="Refresh Now", command=self.refresh_dashboard).pack(pady=5)

    def refresh_dashboard(self):
        # Check Service Status
        stdout, _, code = self.run_command(f"systemctl is-active {self.service_name}")
        if code == 0 and stdout == "active":
            self.status_label.config(text=f"Running ({self.service_name})", foreground="green")
        else:
            self.status_label.config(text=f"Stopped ({self.service_name})", foreground="red")
            
        # Parse Tunnels
        self.update_tunnel_list()

    def update_tunnel_list(self):
        # Clear current list
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        stdout, stderr, code = self.run_command("sudo swanctl --list-sas")
        if code != 0:
            # If command fails (e.g. not root), show error in tree?
            # For now, just return
            return

        # Simple parsing logic for swanctl --list-sas
        # This is a heuristic parser based on typical output
        current_conn = None
        remote_ip = "-"
        virtual_ip = "-"
        bytes_in = "0"
        bytes_out = "0"
        
        lines = stdout.split('\n')
        for line in lines:
            line = line.strip()
            
            # Connection line: "home-net: #1, ESTABLISHED, IKEv2, ..."
            if re.match(r"^[\w-]+: #\d+,", line):
                if current_conn:
                    self.tree.insert("", "end", values=(current_conn, remote_ip, virtual_ip, bytes_in, bytes_out))
                
                current_conn = line.split(':')[0]
                remote_ip = "-"
                virtual_ip = "-"
                bytes_in = "0"
                bytes_out = "0"
                
            # Remote line: "remote '192.168.1.5' @ 192.168.1.5[4500]"
            if line.startswith("remote"):
                # Try to extract IP
                match = re.search(r"@\s*([\d\.]+)", line)
                if match:
                    remote_ip = match.group(1)
            
            # Local TS / Virtual IP often in child SA block
            # "local  10.10.10.1/32"
            if line.startswith("local") and "/" in line and "@" not in line:
                 virtual_ip = line.split()[1]

            # Bytes: "in  c88d...,    1200 bytes"
            if line.startswith("in") and "bytes" in line:
                match = re.search(r"(\d+)\s+bytes", line)
                if match:
                    bytes_in = match.group(1)
            
            if line.startswith("out") and "bytes" in line:
                match = re.search(r"(\d+)\s+bytes", line)
                if match:
                    bytes_out = match.group(1)

        # Add last one
        if current_conn:
            self.tree.insert("", "end", values=(current_conn, remote_ip, virtual_ip, bytes_in, bytes_out))

    def start_service(self):
        self.run_command(f"sudo systemctl start {self.service_name}")
        # Wait for daemon to initialize then load config
        time.sleep(2)
        self.run_command("sudo swanctl --load-all")
        self.refresh_dashboard()

    def stop_service(self):
        self.run_command(f"sudo systemctl stop {self.service_name}")
        self.refresh_dashboard()

    def restart_service(self):
        self.run_command(f"sudo systemctl restart {self.service_name}")
        # Wait for daemon to initialize then load config
        time.sleep(2)
        self.run_command("sudo swanctl --load-all")
        self.refresh_dashboard()

    def sync_with_server(self):
        """Sync configuration with central server."""
        def task():
            try:
                # 1. Get Config
                url = f"{CENTRAL_SERVER_URL}/{DEVICE_ID}/config"
                # Disable SSL verification for self-signed certs (dev only)
                import ssl
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                
                with urllib.request.urlopen(url, context=ctx, timeout=5) as response:
                    if response.status == 200:
                        data = json.loads(response.read().decode())
                        config_text = data.get("config_text", "")
                        
                        if not config_text:
                            self.safe_ui_update(lambda: messagebox.showwarning("Sync", "Server returned empty configuration."))
                            return

                        # Ensure directory exists
                        os.makedirs(os.path.dirname(MANAGED_CONFIG_PATH), exist_ok=True)

                        # Save to file
                        with open(MANAGED_CONFIG_PATH, 'w') as f:
                            f.write(config_text)
                        
                        # Reload StrongSwan
                        stdout, stderr, code = self.run_command("sudo swanctl --load-all")
                        
                        if code == 0:
                            # Report Status back
                            self.report_status_to_server()
                            self.safe_ui_update(lambda: messagebox.showinfo("Sync", "Configuration synced and applied successfully."))
                        else:
                            self.safe_ui_update(lambda: messagebox.showerror("Sync Error", f"Configuration saved but failed to apply:\n{stderr}"))
                    else:
                        self.safe_ui_update(lambda: messagebox.showerror("Sync Error", f"Server returned status code: {response.status}"))
            except urllib.error.URLError as e:
                self.safe_ui_update(lambda: messagebox.showerror("Sync Error", f"Could not connect to server:\n{e}"))
            except Exception as e:
                self.safe_ui_update(lambda: messagebox.showerror("Sync Error", f"An error occurred:\n{e}"))

        threading.Thread(target=task, daemon=True).start()

    def safe_ui_update(self, func):
        """Safely schedule a UI update on the main thread."""
        try:
            if self.winfo_exists():
                self.after(0, func)
        except:
            pass

    def register_device(self):
        """Register this device with the central server."""
        def task():
            try:
                import socket
                hostname = socket.gethostname()
                local_ip = get_local_ip()
                
                url = CENTRAL_SERVER_URL
                device_data = {
                    "id": DEVICE_ID,
                    "name": hostname,
                    "hostname": hostname,
                    "os_type": "LINUX",
                    "ip_address": local_ip,
                    "description": "Linux StrongSwan Agent"
                }
                
                data = json.dumps(device_data).encode('utf-8')
                req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'}, method='POST')
                
                # SSL Context
                import ssl
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                
                with urllib.request.urlopen(req, context=ctx, timeout=5) as response:
                    if response.status in (200, 201):
                        print(f"Device registered successfully with IP: {local_ip}")
                    else:
                        print(f"Device registration returned status: {response.status}")
            except Exception as e:
                print(f"Failed to register device: {e}")
        
        threading.Thread(target=task, daemon=True).start()

    def auto_create_tunnels(self):
        """Automatically create tunnels with other active devices."""
        def task():
            try:
                import socket
                import ssl
                
                local_ip = get_local_ip()
                
                # Get list of all devices from server
                devices_url = CENTRAL_SERVER_URL.replace('/devices', '/devices')
                
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                
                with urllib.request.urlopen(devices_url, context=ctx, timeout=5) as response:
                    if response.status != 200:
                        print(f"Failed to fetch devices: {response.status}")
                        return
                    
                    data = json.loads(response.read().decode())
                    if data.get('status') != 'success':
                        return
                    
                    devices = data.get('devices', [])
                    
                    # Create tunnels to other devices (except self)
                    for device in devices:
                        if device['id'] == DEVICE_ID:
                            continue  # Skip self
                        
                        remote_ip = device.get('ip_address')
                        if not remote_ip or remote_ip == local_ip:
                            continue
                        
                        # Create tunnel to this device
                        tunnel_name = f"Linux-to-{device.get('name', device.get('hostname', 'Device'))}"
                        
                        tunnels_url = CENTRAL_SERVER_URL.replace('/devices', '/tunnels')
                        tunnel_data = {
                            "name": tunnel_name,
                            "device_id": DEVICE_ID,
                            "local_address": local_ip,
                            "local_subnet": f"{local_ip}/32",
                            "remote_gateway": remote_ip,
                            "remote_subnet": f"{remote_ip}/32",
                            "ipsec_mode": "esp-tunnel",
                            "encryption_algorithm": "aes256",
                            "integrity_algorithm": "sha256",
                            "dh_group": "modp2048",
                            "psk": "DefaultPSK123!",
                            "auto_start": True
                        }
                        
                        tunnel_json = json.dumps(tunnel_data).encode('utf-8')
                        req = urllib.request.Request(tunnels_url, data=tunnel_json, 
                                                     headers={'Content-Type': 'application/json'}, 
                                                     method='POST')
                        
                        try:
                            with urllib.request.urlopen(req, context=ctx, timeout=5) as resp:
                                if resp.status in (200, 201):
                                    print(f"Auto-created tunnel: {tunnel_name} to {remote_ip}")
                                else:
                                    print(f"Failed to create tunnel to {remote_ip}: {resp.status}")
                        except urllib.error.HTTPError as e:
                            # Tunnel might already exist, that's okay
                            if e.code == 409:
                                print(f"Tunnel to {remote_ip} already exists")
                            else:
                                print(f"HTTP Error creating tunnel to {remote_ip}: {e.code}")
                        except Exception as e:
                            print(f"Error creating tunnel to {remote_ip}: {e}")
                            
            except Exception as e:
                print(f"Failed to auto-create tunnels: {e}")
        
        threading.Thread(target=task, daemon=True).start()

    def report_status_to_server(self):
        """Report current status to central server."""
        def task():
            try:
                # Check status
                stdout, _, code = self.run_command("sudo swanctl --list-sas")
                status = "CONNECTED" if "ESTABLISHED" in stdout else "DISCONNECTED"
                
                url = f"{CENTRAL_SERVER_URL}/status"
                data = json.dumps({"id": DEVICE_ID, "status": status}).encode('utf-8')
                
                req = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'})
                
                # SSL Context
                import ssl
                ctx = ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
                
                with urllib.request.urlopen(req, context=ctx, timeout=5) as response:
                    if response.status != 200:
                        print(f"Failed to report status: {response.status}")
            except Exception as e:
                print(f"Failed to report status: {e}")
        
        threading.Thread(target=task, daemon=True).start()

    # ==========================================
    # Tab 2: Configuration
    # ==========================================
    def init_config(self):
        control_frame = ttk.Frame(self.tab_config)
        control_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(control_frame, text=f"Editing: {SWANCTL_CONF}").pack(side="left")
        ttk.Button(control_frame, text="Reload File", command=self.load_config_file).pack(side="right", padx=5)
        ttk.Button(control_frame, text="Save & Apply", command=self.save_config_file).pack(side="right", padx=5)
        
        self.config_text = scrolledtext.ScrolledText(self.tab_config, wrap=tk.WORD, font=("Courier", 10))
        self.config_text.pack(fill="both", expand=True, padx=10, pady=5)
        
        self.load_config_file()

    def load_config_file(self):
        if os.path.exists(SWANCTL_CONF):
            try:
                with open(SWANCTL_CONF, 'r') as f:
                    content = f.read()
                self.config_text.delete(1.0, tk.END)
                self.config_text.insert(tk.END, content)
            except Exception as e:
                messagebox.showerror("Error", f"Could not read config file:\n{e}")
        else:
            self.config_text.insert(tk.END, f"# Config file not found at {SWANCTL_CONF}\n# Please create it.")

    def save_config_file(self):
        content = self.config_text.get(1.0, tk.END)
        
        # Write to file (requires sudo/root usually, but if we run this script as sudo it's fine)
        try:
            with open(SWANCTL_CONF, 'w') as f:
                f.write(content)
            
            # Apply changes
            stdout, stderr, code = self.run_command("sudo swanctl --load-all")
            if code == 0:
                messagebox.showinfo("Success", "Configuration saved and applied successfully.")
            else:
                messagebox.showerror("Error", f"Configuration saved but failed to apply:\n{stderr}")
                
        except Exception as e:
            messagebox.showerror("Error", f"Could not write config file:\n{e}")

    # ==========================================
    # Tab 3: Logs
    # ==========================================
    def init_logs(self):
        # Options Frame
        options_frame = ttk.LabelFrame(self.tab_logs, text="Log Options", padding=5)
        options_frame.pack(fill="x", padx=10, pady=5)
        
        # Line Count
        ttk.Label(options_frame, text="Lines:").pack(side="left", padx=5)
        self.log_lines_var = tk.StringVar(value="50")
        lines_combo = ttk.Combobox(options_frame, textvariable=self.log_lines_var, values=["50", "100", "200", "500", "1000"], width=5)
        lines_combo.pack(side="left", padx=5)
        
        # Filter
        ttk.Label(options_frame, text="Filter:").pack(side="left", padx=5)
        self.log_filter_var = tk.StringVar()
        filter_entry = ttk.Entry(options_frame, textvariable=self.log_filter_var, width=20)
        filter_entry.pack(side="left", padx=5)
        
        # Auto Refresh Toggle
        self.auto_refresh_logs_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(options_frame, text="Auto-Refresh (5s)", variable=self.auto_refresh_logs_var).pack(side="left", padx=10)
        
        # Refresh Button
        ttk.Button(options_frame, text="Refresh Now", command=self.refresh_logs).pack(side="right", padx=5)
        
        # Log Viewer
        self.log_text = scrolledtext.ScrolledText(self.tab_logs, wrap=tk.WORD, font=("Courier", 9), state='disabled')
        self.log_text.pack(fill="both", expand=True, padx=10, pady=5)
        
        # Initial Load
        self.refresh_logs()

    def refresh_logs(self):
        lines = self.log_lines_var.get()
        filter_text = self.log_filter_var.get().strip()
        
        cmd = f"journalctl -u {self.service_name} -n {lines} --no-pager"
        
        if filter_text:
            # Escape simple quotes for shell safety
            safe_filter = filter_text.replace("'", "'\\''")
            cmd += f" | grep -i '{safe_filter}'"
            
        stdout, stderr, code = self.run_command(cmd)
        
        self.log_text.config(state='normal')
        self.log_text.delete(1.0, tk.END)
        
        # grep returns 1 if no matches found, which is not an error for us
        if code == 0:
             self.log_text.insert(tk.END, stdout)
        elif code == 1 and filter_text:
             self.log_text.insert(tk.END, f"No logs found matching: {filter_text}")
        else:
            self.log_text.insert(tk.END, f"Error fetching logs (Code {code}):\n{stderr}")
            
        self.log_text.see(tk.END)
        self.log_text.config(state='disabled')

    # ==========================================
    # Tab 4: Diagnostics
    # ==========================================
    def init_diagnostics(self):
        # Ping Section
        ping_frame = ttk.LabelFrame(self.tab_diagnostics, text="Ping Tool", padding=10)
        ping_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(ping_frame, text="Target IP:").pack(side="left")
        self.ping_entry = ttk.Entry(ping_frame, width=20)
        self.ping_entry.pack(side="left", padx=5)
        ttk.Button(ping_frame, text="Ping", command=self.run_ping).pack(side="left")
        
        # Traceroute Section
        trace_frame = ttk.LabelFrame(self.tab_diagnostics, text="Traceroute Tool", padding=10)
        trace_frame.pack(fill="x", padx=10, pady=5)
        
        ttk.Label(trace_frame, text="Target IP:").pack(side="left")
        self.trace_entry = ttk.Entry(trace_frame, width=20)
        self.trace_entry.pack(side="left", padx=5)
        ttk.Button(trace_frame, text="Traceroute", command=self.run_trace).pack(side="left")
        
        # Output Area
        self.diag_output = scrolledtext.ScrolledText(self.tab_diagnostics, wrap=tk.WORD, font=("Courier", 10))
        self.diag_output.pack(fill="both", expand=True, padx=10, pady=5)

    def run_ping(self):
        target = self.ping_entry.get().strip()
        if not target:
            return
        
        self.diag_output.insert(tk.END, f"\n--- Pinging {target} ---\n")
        self.diag_output.see(tk.END)
        
        def task():
            stdout, stderr, code = self.run_command(f"ping -c 4 {target}")
            self.diag_output.insert(tk.END, stdout + "\n")
            if stderr:
                self.diag_output.insert(tk.END, f"Error: {stderr}\n")
            self.diag_output.see(tk.END)
            
        threading.Thread(target=task, daemon=True).start()

    def run_trace(self):
        target = self.trace_entry.get().strip()
        if not target:
            return
            
        self.diag_output.insert(tk.END, f"\n--- Traceroute to {target} ---\n")
        self.diag_output.see(tk.END)
        
        def task():
            # Try traceroute, fall back to tracepath
            cmd = f"traceroute -n {target}"
            stdout, stderr, code = self.run_command(cmd)
            
            if code != 0:
                cmd = f"tracepath -n {target}"
                stdout, stderr, code = self.run_command(cmd)
                
            self.diag_output.insert(tk.END, stdout + "\n")
            if stderr:
                self.diag_output.insert(tk.END, f"Error: {stderr}\n")
            self.diag_output.see(tk.END)
            
        threading.Thread(target=task, daemon=True).start()

    # ==========================================
    # Auto Refresh
    # ==========================================
    def start_auto_refresh(self):
        # Refresh Dashboard every 10 seconds
        self.refresh_dashboard()
        
        # Refresh Logs every 5 seconds
        self.refresh_logs()
        
        # Schedule next runs
        self.after(10000, self.auto_refresh_dashboard_loop)
        self.after(5000, self.auto_refresh_logs_loop)

    def auto_refresh_dashboard_loop(self):
        self.refresh_dashboard()
        self.after(10000, self.auto_refresh_dashboard_loop)

    def auto_refresh_logs_loop(self):
        if self.auto_refresh_logs_var.get():
            self.refresh_logs()
        self.after(5000, self.auto_refresh_logs_loop)

if __name__ == "__main__":
    # Check for sudo
    if os.geteuid() != 0:
        print("WARNING: This application should be run with sudo to manage StrongSwan.")
        # We don't exit, just warn, so UI can still be tested without root
    
    app = LinuxAgentApp()
    app.mainloop()
