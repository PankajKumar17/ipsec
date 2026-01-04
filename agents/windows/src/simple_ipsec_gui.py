"""
Windows IPsec Connection Manager - Simple GUI

Easy-to-use GUI for establishing IPsec tunnels between Windows machines.
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import logging
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(__file__))

from windows_ipsec_native import WindowsNativeIPsec, quick_setup_windows_to_windows
import subprocess


class IPsecManagerGUI:
    """Simple GUI for Windows IPsec tunnel management."""
    
    def __init__(self, root):
        """Initialize GUI."""
        self.root = root
        self.root.title("Windows IPsec Connection Manager")
        self.root.geometry("700x600")
        self.root.resizable(True, True)
        
        # IPsec manager
        self.manager = WindowsNativeIPsec()
        
        # Status
        self.tunnel_active = False
        self.current_tunnel_name = None
        
        # Setup GUI
        self._create_widgets()
        self._setup_logging()
        
        # Check admin privileges
        self._check_admin()
    
    def _create_widgets(self):
        """Create GUI widgets."""
        # Title
        title_frame = tk.Frame(self.root, bg="#003366", height=60)
        title_frame.pack(fill=tk.X, padx=0, pady=0)
        title_frame.pack_propagate(False)
        
        title_label = tk.Label(
            title_frame,
            text="🔒 Windows IPsec Connection Manager",
            font=("Arial", 16, "bold"),
            fg="white",
            bg="#003366"
        )
        title_label.pack(pady=15)
        
        # Main content
        content_frame = tk.Frame(self.root, padx=20, pady=10)
        content_frame.pack(fill=tk.BOTH, expand=True)
        
        # Configuration section
        config_frame = tk.LabelFrame(
            content_frame,
            text=" Connection Configuration ",
            font=("Arial", 10, "bold"),
            padx=10,
            pady=10
        )
        config_frame.pack(fill=tk.X, pady=(0, 10))
        
        # Local IP
        tk.Label(config_frame, text="Your IP Address:", font=("Arial", 9)).grid(
            row=0, column=0, sticky=tk.W, pady=5
        )
        self.local_ip_var = tk.StringVar(value="10.221.108.81")
        self.local_ip_entry = tk.Entry(
            config_frame,
            textvariable=self.local_ip_var,
            font=("Arial", 9),
            width=30
        )
        self.local_ip_entry.grid(row=0, column=1, sticky=tk.W, pady=5, padx=10)
        
        # Get current IP button
        tk.Button(
            config_frame,
            text="Detect",
            command=self._detect_local_ip,
            font=("Arial", 8)
        ).grid(row=0, column=2, pady=5)
        
        # Remote IP
        tk.Label(config_frame, text="Remote IP Address:", font=("Arial", 9)).grid(
            row=1, column=0, sticky=tk.W, pady=5
        )
        self.remote_ip_var = tk.StringVar(value="10.221.108.1")
        self.remote_ip_entry = tk.Entry(
            config_frame,
            textvariable=self.remote_ip_var,
            font=("Arial", 9),
            width=30
        )
        self.remote_ip_entry.grid(row=1, column=1, sticky=tk.W, pady=5, padx=10)
        
        # PSK
        tk.Label(config_frame, text="Pre-Shared Key:", font=("Arial", 9)).grid(
            row=2, column=0, sticky=tk.W, pady=5
        )
        self.psk_var = tk.StringVar(value="unified-ipsec-psk-2025-secure")
        self.psk_entry = tk.Entry(
            config_frame,
            textvariable=self.psk_var,
            font=("Arial", 9),
            width=30,
            show="*"
        )
        self.psk_entry.grid(row=2, column=1, sticky=tk.W, pady=5, padx=10)
        
        # Show PSK checkbox
        self.show_psk_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            config_frame,
            text="Show",
            variable=self.show_psk_var,
            command=self._toggle_psk_visibility,
            font=("Arial", 8)
        ).grid(row=2, column=2, pady=5)
        
        # Control buttons
        button_frame = tk.Frame(content_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        self.connect_btn = tk.Button(
            button_frame,
            text="🔗 Connect",
            command=self._connect_tunnel,
            font=("Arial", 10, "bold"),
            bg="#28a745",
            fg="white",
            width=15,
            height=2
        )
        self.connect_btn.pack(side=tk.LEFT, padx=5)
        
        self.disconnect_btn = tk.Button(
            button_frame,
            text="✖ Disconnect",
            command=self._disconnect_tunnel,
            font=("Arial", 10, "bold"),
            bg="#dc3545",
            fg="white",
            width=15,
            height=2,
            state=tk.DISABLED
        )
        self.disconnect_btn.pack(side=tk.LEFT, padx=5)
        
        self.status_btn = tk.Button(
            button_frame,
            text="📊 Check Status",
            command=self._check_status,
            font=("Arial", 10),
            width=15,
            height=2
        )
        self.status_btn.pack(side=tk.LEFT, padx=5)
        
        # Status section
        status_frame = tk.LabelFrame(
            content_frame,
            text=" Status ",
            font=("Arial", 10, "bold"),
            padx=10,
            pady=10
        )
        status_frame.pack(fill=tk.X, pady=10)
        
        self.status_label = tk.Label(
            status_frame,
            text="⚪ Not Connected",
            font=("Arial", 11, "bold"),
            fg="#6c757d"
        )
        self.status_label.pack()
        
        # Log section
        log_frame = tk.LabelFrame(
            content_frame,
            text=" Activity Log ",
            font=("Arial", 10, "bold"),
            padx=5,
            pady=5
        )
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            font=("Consolas", 8),
            height=10,
            state=tk.DISABLED,
            bg="#f8f9fa"
        )
        self.log_text.pack(fill=tk.BOTH, expand=True)
    
    def _setup_logging(self):
        """Setup logging to GUI."""
        class GUILogHandler(logging.Handler):
            def __init__(self, text_widget):
                super().__init__()
                self.text_widget = text_widget
            
            def emit(self, record):
                msg = self.format(record)
                self.text_widget.configure(state=tk.NORMAL)
                self.text_widget.insert(tk.END, msg + '\n')
                self.text_widget.see(tk.END)
                self.text_widget.configure(state=tk.DISABLED)
        
        # Configure logging
        logger = logging.getLogger()
        logger.setLevel(logging.INFO)
        
        # Add GUI handler
        gui_handler = GUILogHandler(self.log_text)
        gui_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(levelname)s - %(message)s', '%H:%M:%S')
        )
        logger.addHandler(gui_handler)
    
    def _check_admin(self):
        """Check if running as administrator."""
        try:
            import ctypes
            is_admin = ctypes.windll.shell32.IsUserAnAdmin()
            
            if not is_admin:
                messagebox.showwarning(
                    "Administrator Required",
                    "This application requires Administrator privileges to configure IPsec.\n\n"
                    "Please restart as Administrator:\n"
                    "Right-click → Run as administrator"
                )
                self.log_message("⚠ WARNING: Not running as Administrator", "warning")
            else:
                self.log_message("✓ Running with Administrator privileges", "info")
        except:
            pass
    
    def _detect_local_ip(self):
        """Detect local IP address."""
        try:
            import socket
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            
            self.local_ip_var.set(local_ip)
            self.log_message(f"✓ Detected local IP: {local_ip}", "info")
        except Exception as e:
            self.log_message(f"✗ Failed to detect IP: {e}", "error")
    
    def _toggle_psk_visibility(self):
        """Toggle PSK visibility."""
        if self.show_psk_var.get():
            self.psk_entry.config(show="")
        else:
            self.psk_entry.config(show="*")
    
    def _connect_tunnel(self):
        """Connect IPsec tunnel."""
        local_ip = self.local_ip_var.get().strip()
        remote_ip = self.remote_ip_var.get().strip()
        psk = self.psk_var.get().strip()
        
        if not local_ip or not remote_ip or not psk:
            messagebox.showerror("Error", "Please fill in all fields")
            return
        
        self.log_message(f"Connecting to {remote_ip}...", "info")
        self.connect_btn.config(state=tk.DISABLED)
        
        def connect_thread():
            try:
                # Create tunnel
                tunnel_name = f"UnifiedIPsec_to_{remote_ip.replace('.', '_')}"
                success = self.manager.create_tunnel(
                    name=tunnel_name,
                    local_ip=local_ip,
                    remote_ip=remote_ip,
                    psk=psk,
                    mode="tunnel",
                    encryption="AES256",
                    integrity="SHA256",
                    dh_group="dhgroup14"
                )
                
                if success:
                    self.current_tunnel_name = tunnel_name
                    self.tunnel_active = True
                    
                    self.log_message(f"✓ Tunnel created: {tunnel_name}", "info")
                    
                    # Test connectivity
                    stats = self.manager.test_connectivity(remote_ip, count=4)
                    
                    if stats.get('success'):
                        self.log_message("✓ Connectivity test passed", "info")
                        
                        # Generate traffic for SA negotiation
                        self.log_message("Generating traffic for IPsec negotiation...", "info")
                        self.manager.generate_traffic(remote_ip, count=15)
                        
                        # Check status
                        import time
                        time.sleep(2)
                        self._check_status()
                        
                        # Update UI
                        self.root.after(0, lambda: self._update_connected_ui())
                    else:
                        self.log_message("⚠ Remote peer not reachable", "warning")
                        self.log_message("Ensure remote machine is online and configured", "info")
                        self.root.after(0, lambda: self._update_connected_ui())
                else:
                    self.log_message("✗ Failed to create tunnel", "error")
                    self.root.after(0, lambda: self.connect_btn.config(state=tk.NORMAL))
            
            except Exception as e:
                self.log_message(f"✗ Error: {e}", "error")
                self.root.after(0, lambda: self.connect_btn.config(state=tk.NORMAL))
        
        threading.Thread(target=connect_thread, daemon=True).start()
    
    def _update_connected_ui(self):
        """Update UI for connected state."""
        self.status_label.config(
            text="🟢 Connected (Waiting for SA)",
            fg="#28a745"
        )
        self.disconnect_btn.config(state=tk.NORMAL)
        self.connect_btn.config(state=tk.DISABLED)
    
    def _disconnect_tunnel(self):
        """Disconnect IPsec tunnel."""
        if not self.current_tunnel_name:
            return
        
        self.log_message(f"Disconnecting {self.current_tunnel_name}...", "info")
        
        success = self.manager.remove_tunnel(self.current_tunnel_name)
        
        if success:
            self.log_message("✓ Tunnel removed", "info")
            self.tunnel_active = False
            self.current_tunnel_name = None
            
            self.status_label.config(
                text="⚪ Not Connected",
                fg="#6c757d"
            )
            self.connect_btn.config(state=tk.NORMAL)
            self.disconnect_btn.config(state=tk.DISABLED)
        else:
            self.log_message("✗ Failed to remove tunnel", "error")
    
    def _check_status(self):
        """Check tunnel status."""
        if not self.current_tunnel_name:
            self.log_message("No active tunnel", "info")
            return
        
        self.log_message("Checking tunnel status...", "info")
        
        def check_thread():
            try:
                status = self.manager.get_tunnel_status(self.current_tunnel_name)
                
                if status:
                    self.log_message(f"Rule Active: {status.get('rule_active')}", "info")
                    self.log_message(f"Main Mode SA: {status.get('has_main_mode_sa')}", "info")
                    self.log_message(f"Quick Mode SA (ESP): {status.get('has_quick_mode_sa')}", "info")
                    
                    if status.get('encrypted'):
                        self.log_message("✓✓✓ TUNNEL IS ENCRYPTED! ✓✓✓", "info")
                        self.root.after(0, lambda: self.status_label.config(
                            text="🟢 Connected & Encrypted",
                            fg="#28a745"
                        ))
                    else:
                        self.log_message("○ Tunnel configured, waiting for encryption...", "info")
                else:
                    self.log_message("✗ Tunnel status unavailable", "warning")
            
            except Exception as e:
                self.log_message(f"✗ Error checking status: {e}", "error")
        
        threading.Thread(target=check_thread, daemon=True).start()
    
    def log_message(self, message, level="info"):
        """Log message to GUI."""
        logger = logging.getLogger()
        if level == "info":
            logger.info(message)
        elif level == "warning":
            logger.warning(message)
        elif level == "error":
            logger.error(message)


def main():
    """Main entry point."""
    root = tk.Tk()
    app = IPsecManagerGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
