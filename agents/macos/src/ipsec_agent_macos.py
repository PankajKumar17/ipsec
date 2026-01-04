#!/usr/bin/env python3
"""
IPsec Agent for macOS
Manages strongSwan/racoon IPsec tunnels based on central management commands.
"""

import os
import sys
import json
import time
import logging
import subprocess
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# Configuration
CONFIG_FILE = '/Library/Application Support/UnifiedIPsec/config.json'
LOG_FILE = '/var/log/unified-ipsec-agent.log'

# Find ipsec binary
def find_ipsec_binary():
    """Find the ipsec binary path."""
    paths = [
        '/opt/homebrew/bin/ipsec',  # Apple Silicon Homebrew
        '/usr/local/bin/ipsec',      # Intel Homebrew  
        '/usr/sbin/ipsec',           # System path
    ]
    for path in paths:
        if os.path.exists(path):
            return path
    return 'ipsec'  # Fallback to PATH

IPSEC_BIN = find_ipsec_binary()

# strongSwan config location depends on Homebrew prefix
if IPSEC_BIN.startswith('/opt/homebrew/'):
    _ETC_DIR = '/opt/homebrew/etc'
else:
    _ETC_DIR = '/usr/local/etc'

IPSEC_CONF = f"{_ETC_DIR}/ipsec.conf"
IPSEC_SECRETS = f"{_ETC_DIR}/ipsec.secrets"

# Setup logging
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class MacOSIPsecAgent:
    """macOS IPsec Agent"""
    
    def __init__(self):
        self.config = self.load_config()
        self.device_id = self.config.get('device_id')
        self.server_url = self.config.get('server_url', 'http://localhost:8443')
        self.poll_interval = self.config.get('poll_interval', 30)
        
    def load_config(self):
        """Load agent configuration."""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        return {}
    
    def save_config(self, config):
        """Save agent configuration."""
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=2)
        self.config = config
    
    def get_system_info(self):
        """Get macOS system information."""
        hostname = socket.gethostname()
        
        # Get macOS version
        try:
            version = subprocess.check_output(['sw_vers', '-productVersion']).decode().strip()
        except:
            version = 'unknown'
        
        # Get IP address (try multiple interfaces)
        ip_address = '127.0.0.1'
        for iface in ['en0', 'en1', 'en2']:
            try:
                ip = subprocess.check_output(['ipconfig', 'getifaddr', iface], 
                                           stderr=subprocess.DEVNULL).decode().strip()
                if ip and ip != '127.0.0.1':
                    ip_address = ip
                    break
            except:
                continue
        
        return {
            'hostname': hostname,
            'platform': 'macos',
            'ip_address': ip_address,
            'os_version': version
        }
    
    def register_device(self):
        """Register this macOS device with central management."""
        logger.info("Registering device with central management...")
        
        system_info = self.get_system_info()
        system_info['agent_version'] = '1.0.0'
        system_info['name'] = system_info['hostname']
        
        status_code, data, raw_text = self._http_json(
            method='POST',
            url=f'{self.server_url}/api/v1/devices',
            json_body=system_info,
            timeout=10,
        )

        if status_code in (200, 201) and isinstance(data, dict):
            device = data.get('device', {}) if isinstance(data.get('device', {}), dict) else {}
            self.device_id = device.get('id') or data.get('id')

            if self.device_id:
                self.config['device_id'] = self.device_id
                self.save_config(self.config)
                logger.info(f"Device registered successfully: {self.device_id}")
                logger.info(f"System info: {system_info}")
                return True

            logger.error("No device ID in response")
            logger.error(f"Response: {raw_text}")
            return False

        logger.error(f"Failed to register device: {status_code}")
        if raw_text:
            logger.error(f"Response: {raw_text}")
        return False
    
    def fetch_tunnels(self):
        """Fetch tunnel configurations from server."""
        if not self.device_id:
            logger.warning("No device ID, cannot fetch tunnels")
            return []

        status_code, data, raw_text = self._http_json(
            method='GET',
            url=f'{self.server_url}/api/v1/tunnels',
            params={'device_id': self.device_id},
            timeout=10,
        )

        if status_code == 200 and isinstance(data, dict):
            tunnels = data.get('tunnels', [])
            if isinstance(tunnels, list):
                logger.info(f"Fetched {len(tunnels)} tunnel(s) from server")
                return tunnels
            logger.error("Invalid tunnels payload (not a list)")
            logger.error(f"Response: {raw_text}")
            return []

        logger.error(f"Failed to fetch tunnels: {status_code}")
        if raw_text:
            logger.error(f"Response: {raw_text}")
        return []

    def _http_json(self, method, url, json_body=None, params=None, timeout=10):
        """Perform an HTTP request and return (status_code, json_or_none, raw_text)."""
        try:
            if params:
                query = urllib.parse.urlencode(params)
                sep = '&' if urllib.parse.urlsplit(url).query else '?'
                url = f"{url}{sep}{query}"

            headers = {
                'Accept': 'application/json',
            }

            data_bytes = None
            if json_body is not None:
                headers['Content-Type'] = 'application/json'
                data_bytes = json.dumps(json_body).encode('utf-8')

            req = urllib.request.Request(url=url, data=data_bytes, method=method, headers=headers)

            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = getattr(resp, 'status', 200)
                raw = resp.read().decode('utf-8', errors='replace')
                try:
                    return status_code, json.loads(raw) if raw else None, raw
                except Exception:
                    return status_code, None, raw

        except urllib.error.HTTPError as e:
            raw = ''
            try:
                raw = e.read().decode('utf-8', errors='replace')
            except Exception:
                pass
            try:
                data = json.loads(raw) if raw else None
            except Exception:
                data = None
            return e.code, data, raw
        except Exception as e:
            logger.error(f"HTTP error: {e}")
            return 0, None, None

    def _ipsec_cmd(self):
        if os.geteuid() == 0:
            return [IPSEC_BIN]
        return ['sudo', IPSEC_BIN]
    
    def configure_strongswan(self, tunnels):
        """Generate strongSwan configuration."""
        
        if not tunnels:
            logger.info("No active tunnels to configure")
            return False
        
        # Generate ipsec.conf
        conf_lines = [
            "config setup",
            "    charondebug=\"ike 2, knl 2, cfg 2\"",
            "    uniqueids=no",
            ""
        ]
        
        secrets_lines = []
        
        for tunnel in tunnels:
            if not tunnel.get('is_active', True):
                continue
                
            conn_name = tunnel['name'].replace(' ', '-').replace('_', '-')
            local_ip = tunnel.get('local_address', '0.0.0.0')
            remote_ip = tunnel.get('remote_gateway', '0.0.0.0')
            
            conf_lines.extend([
                f"conn {conn_name}",
                f"    left={local_ip}",
                f"    right={remote_ip}",
            ])
            
            # Subnets
            if tunnel.get('local_subnet'):
                conf_lines.append(f"    leftsubnet={tunnel['local_subnet']}")
            if tunnel.get('remote_subnet'):
                conf_lines.append(f"    rightsubnet={tunnel['remote_subnet']}")
            
            # IPsec mode
            mode = tunnel.get('ipsec_mode', 'esp-tunnel')
            is_tunnel_mode = 'tunnel' in mode
            if is_tunnel_mode:
                conf_lines.append("    type=tunnel")
            else:
                conf_lines.append("    type=transport")

            # Subnets / traffic selectors
            # For IKEv2 tunnel mode, traffic selectors are required. If the server does not
            # provide subnets, default to host /32 selectors so a host-to-host tunnel can form.
            local_subnet = tunnel.get('local_subnet')
            remote_subnet = tunnel.get('remote_subnet')
            if local_subnet:
                conf_lines.append(f"    leftsubnet={local_subnet}")
            if remote_subnet:
                conf_lines.append(f"    rightsubnet={remote_subnet}")

            if is_tunnel_mode and not local_subnet and not remote_subnet:
                if local_ip not in ('0.0.0.0', '127.0.0.1') and remote_ip not in ('0.0.0.0', '127.0.0.1'):
                    conf_lines.append(f"    leftsubnet={local_ip}/32")
                    conf_lines.append(f"    rightsubnet={remote_ip}/32")
            
            # Crypto
            enc = tunnel.get('encryption_algorithm', 'aes256')
            integ = tunnel.get('integrity_algorithm', 'sha256')
            dh = tunnel.get('dh_group', 'modp2048')
            
            # Map algorithm names to strongSwan format
            enc_map = {
                'aes256': 'aes256', 'aes192': 'aes192', 'aes128': 'aes128',
                'aes256gcm': 'aes256gcm16', 'aes128gcm': 'aes128gcm16'
            }
            integ_map = {
                'sha256': 'sha256', 'sha384': 'sha384', 'sha512': 'sha512',
                'sha1': 'sha1', 'md5': 'md5'
            }
            dh_map = {
                'modp2048': 'modp2048', 'modp3072': 'modp3072',
                'modp4096': 'modp4096', 'group14': 'modp2048'
            }
            
            enc_formatted = enc_map.get(enc.lower(), enc)
            integ_formatted = integ_map.get(integ.lower(), integ)
            dh_formatted = dh_map.get(dh.lower(), dh)

            # Windows IPsec defaults may negotiate SHA1 for IKE even when QM is SHA256.
            # Provide a small set of compatible fallbacks and avoid strict "!".
            ike_proposals = [f"{enc_formatted}-{integ_formatted}-{dh_formatted}"]

            # For ESP, offer both PFS and non-PFS proposals for interop.
            # Windows frequently defaults to no PFS unless explicitly configured.
            esp_proposals = [
                f"{enc_formatted}-{integ_formatted}",
                f"{enc_formatted}-{integ_formatted}-{dh_formatted}",
            ]

            # De-duplicate while preserving order (strongSwan accepts comma-separated list)
            def _dedupe(items):
                seen = set()
                out = []
                for item in items:
                    if item not in seen:
                        out.append(item)
                        seen.add(item)
                return out

            if integ_formatted != 'sha1':
                ike_proposals.append(f"{enc_formatted}-sha1-{dh_formatted}")
                esp_proposals.extend([
                    f"{enc_formatted}-sha1",
                    f"{enc_formatted}-sha1-{dh_formatted}",
                ])

            if enc_formatted == 'aes256':
                ike_proposals.append(f"aes128-{integ_formatted}-{dh_formatted}")
                esp_proposals.extend([
                    f"aes128-{integ_formatted}",
                    f"aes128-{integ_formatted}-{dh_formatted}",
                ])
                if integ_formatted != 'sha1':
                    ike_proposals.append(f"aes128-sha1-{dh_formatted}")
                    esp_proposals.extend([
                        "aes128-sha1",
                        f"aes128-sha1-{dh_formatted}",
                    ])

            # Windows default Main Mode proposals are often DH2/AES128/SHA1 (and sometimes 3DES).
            # Include them as fallbacks so we can interop even when Windows can't be configured
            # to use DH14/AES256/SHA256 for IKE.
            ike_proposals.extend([
                "aes128-sha1-modp1024",
                "aes256-sha1-modp1024",
                "3des-sha1-modp1024",
            ])

            ike_proposals = _dedupe(ike_proposals)
            esp_proposals = _dedupe(esp_proposals)

            ike_version_raw = tunnel.get('ike_version', 2)
            try:
                ike_version_int = int(str(ike_version_raw).strip().lower().replace('ikev', ''))
            except Exception:
                ike_version_int = 2
            keyexchange = 'ikev1' if ike_version_int == 1 else 'ikev2'
            
            conf_lines.extend([
                f"    ike={','.join(ike_proposals)}",
                f"    esp={','.join(esp_proposals)}",
                f"    keyexchange={keyexchange}",
                "    authby=secret",
                "    auto=start",
                "    dpdaction=restart",
                "    closeaction=restart",
                "    lifetime=1h",
                ""
            ])
            
            # Add PSK to secrets
            # Note: In production, PSK should come from secure API endpoint
            psk = tunnel.get('psk', 'ChangeMe123!')
            secrets_lines.append(
                f"{tunnel.get('local_address', '0.0.0.0')} "
                f"{tunnel.get('remote_gateway', '0.0.0.0')} : PSK \"{psk}\""
            )
        
        # Write configuration files
        try:
            conf_text = '\n'.join(conf_lines)
            secrets_text = '\n'.join(secrets_lines)

            target_pairs = [(IPSEC_CONF, IPSEC_SECRETS)]

            # Also write to the alternate prefix so config is picked up regardless of
            # whether strongSwan was installed under /opt/homebrew or /usr/local.
            alt_etc_dir = '/usr/local/etc' if _ETC_DIR == '/opt/homebrew/etc' else '/opt/homebrew/etc'
            alt_conf = f"{alt_etc_dir}/ipsec.conf"
            alt_secrets = f"{alt_etc_dir}/ipsec.secrets"
            if (alt_conf, alt_secrets) != (IPSEC_CONF, IPSEC_SECRETS):
                target_pairs.append((alt_conf, alt_secrets))

            for conf_path, secrets_path in target_pairs:
                os.makedirs(os.path.dirname(conf_path), exist_ok=True)
                with open(conf_path, 'w') as f:
                    f.write(conf_text)

                with open(secrets_path, 'w') as f:
                    f.write(secrets_text)

                os.chmod(secrets_path, 0o600)

            logger.info(f"✅ Configured {len(tunnels)} tunnel(s)")
            logger.info(f"Config written to: {IPSEC_CONF}")
            if len(target_pairs) > 1:
                logger.info(f"Config also written to: {alt_conf}")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to write config: {e}")
            return False
    
    def restart_ipsec(self):
        """Restart IPsec service."""
        try:
            # Stop strongSwan
            logger.info("Stopping IPsec...")
            subprocess.run(self._ipsec_cmd() + ['stop'], check=False,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(2)
            
            # Start strongSwan
            logger.info("Starting IPsec...")
            result = subprocess.run(self._ipsec_cmd() + ['start'],
                                  capture_output=True, text=True)
            
            if result.returncode == 0:
                logger.info("✅ IPsec restarted successfully")
                time.sleep(3)  # Wait for tunnels to establish
                return True
            else:
                logger.error(f"❌ Failed to restart IPsec: {result.stderr}")
                return False
                
        except Exception as e:
            logger.error(f"❌ Error restarting IPsec: {e}")
            return False
    
    def get_tunnel_status(self):
        """Get status of all IPsec tunnels."""
        try:
            result = subprocess.run(
                self._ipsec_cmd() + ['status'],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            output = result.stdout
            active_count = output.count('ESTABLISHED')
            
            logger.info(f"📊 Active tunnels: {active_count}")
            
            return {
                'output': output,
                'active_tunnels': active_count,
                'established': active_count > 0
            }
            
        except Exception as e:
            logger.error(f"Error getting status: {e}")
            return {'active_tunnels': 0, 'established': False}
    
    def check_strongswan_installed(self):
        """Check if strongSwan is installed."""
        try:
            # Check common paths for ipsec binary
            paths = [
                '/opt/homebrew/bin/ipsec',  # Apple Silicon Homebrew
                '/usr/local/bin/ipsec',      # Intel Homebrew
                '/usr/sbin/ipsec',           # System path
            ]
            
            for path in paths:
                if os.path.exists(path):
                    logger.info(f"✅ Found strongSwan at: {path}")
                    return True
            
            # Fallback to which command
            result = subprocess.run(['which', 'ipsec'], 
                                  capture_output=True, 
                                  text=True)
            if result.returncode == 0:
                logger.info(f"✅ Found strongSwan at: {result.stdout.strip()}")
                return True
                
            return False
        except Exception as e:
            logger.error(f"Error checking strongSwan: {e}")
            return False
    
    def run(self):
        """Main agent loop."""
        logger.info("=" * 60)
        logger.info("🚀 macOS IPsec Agent starting...")
        logger.info("=" * 60)
        
        # Check strongSwan installation
        if not self.check_strongswan_installed():
            logger.error("❌ strongSwan not installed!")
            logger.error("Install with: brew install strongswan")
            return
        
        logger.info("✅ strongSwan is installed")
        logger.info(f"📡 Server URL: {self.server_url}")
        
        # Register device if not already registered
        if not self.device_id:
            logger.info("🔑 No device ID found, registering...")
            if not self.register_device():
                logger.error("❌ Failed to register device. Retrying in 10 seconds...")
                time.sleep(10)
                if not self.register_device():
                    logger.error("❌ Registration failed twice. Exiting.")
                    return
        else:
            logger.info(f"✅ Device ID: {self.device_id}")
        
        logger.info(f"⏱️  Poll interval: {self.poll_interval} seconds")
        logger.info("=" * 60)
        logger.info("🔄 Entering main polling loop...")
        sys.stdout.flush()  # Force flush to ensure logs appear
        
        iteration = 0
        while True:
            try:
                iteration += 1
                logger.info(f"\n--- Iteration {iteration} ---")
                
                # Fetch tunnel configurations
                tunnels = self.fetch_tunnels()
                
                if tunnels:
                    logger.info(f"🔧 Configuring {len(tunnels)} tunnel(s)...")
                    
                    # Configure strongSwan
                    if self.configure_strongswan(tunnels):
                        # Restart IPsec
                        if self.restart_ipsec():
                            # Get status
                            status = self.get_tunnel_status()
                            if status['established']:
                                logger.info("✅ Tunnels established successfully!")
                            else:
                                logger.warning("⚠️  No tunnels established yet")
                else:
                    logger.info("ℹ️  No tunnels configured for this device")
                
                # Sleep before next poll
                logger.info(f"💤 Sleeping for {self.poll_interval} seconds...")
                time.sleep(self.poll_interval)
                
            except KeyboardInterrupt:
                logger.info("\n🛑 Agent stopped by user")
                break
            except Exception as e:
                logger.error(f"❌ Error in main loop: {e}", exc_info=True)
                time.sleep(self.poll_interval)


if __name__ == '__main__':
    agent = MacOSIPsecAgent()
    agent.run()
