
# MAPPING DICTIONARIES (The "Glue" between UI and Device)
# Maps UI Dropdown values to StrongSwan/PowerShell strings

ALGO_MAP = {
    "AES-256": {
        "strongswan": "aes256-sha256-modp2048",
        "windows_cipher": "AES256",
        "windows_hash": "SHA256"
    },
    "AES-128": {
        "strongswan": "aes128-sha256-modp2048",
        "windows_cipher": "AES128",
        "windows_hash": "SHA256"
    },
    "aes256": {
        "strongswan": "aes256-sha256-modp2048",
        "windows_cipher": "AES256",
        "windows_hash": "SHA256"
    },
    "aes128": {
        "strongswan": "aes128-sha256-modp2048",
        "windows_cipher": "AES128",
        "windows_hash": "SHA256"
    }
}

MODE_MAP = {
    "ESP Tunnel": "tunnel",
    "ESP Transport": "transport",
    "AH Tunnel": "tunnel", # Note: AH requires extra flags
    "esp-tunnel": "tunnel",
    "esp-transport": "transport"
}

def generate_linux_config(ui_data):
    """Generates swanctl.conf content based on UI input"""
    algo_settings = ALGO_MAP.get(ui_data.get('encryption_algo', 'AES-256'), ALGO_MAP['AES-256'])
    mode_setting = MODE_MAP.get(ui_data.get('ipsec_mode', 'ESP Tunnel'), 'tunnel')
    
    # Template injection
    config = f"""
   {ui_data['tunnel_name']} {{
      local_addrs = {ui_data['local_ip']}
      remote_addrs = {ui_data['remote_ip']}
      
      local {{
         auth = psk
         id = {ui_data['local_ip']}
      }}
      remote {{
         auth = psk
         id = {ui_data['remote_ip']}
      }}
      
      children {{
         net {{
            local_ts = {ui_data.get('local_subnet', '0.0.0.0/0')}
            remote_ts = {ui_data.get('remote_subnet', '0.0.0.0/0')}
            esp_proposals = {algo_settings['strongswan']}
            mode = {mode_setting}
         }}
      }}
   }}
"""
    return config

def generate_linux_secrets(ui_data):
    return f"""
   ike-{ui_data['tunnel_name']} {{
      id = {ui_data['remote_ip']}
      secret = "{ui_data['psk']}"
   }}
"""

def generate_windows_script(ui_data):
    """Generates PowerShell commands based on UI input"""
    algo = ALGO_MAP.get(ui_data.get('encryption_algo', 'AES-256'), ALGO_MAP['AES-256'])
    
    script = f"""
    $Name = "{ui_data['tunnel_name']}"
    $Server = "{ui_data['remote_ip']}"
    $PSK = "{ui_data['psk']}"
    
    # 1. Create Tunnel
    Add-VpnConnection -Name $Name -ServerAddress $Server -TunnelType "Ikev2" -AuthenticationMethod "MachineCertificate" -EncryptionLevel "Required" -SplitTunneling $False -Force
    
    # 2. Set PSK (If using PSK instead of Certs)
    # Note: Windows PSK support via PowerShell is tricky; usually requires L2TP or specific registry edits. 
    # For IKEv2 MachineCert is standard. If using PSK, you might use 'rasdial' storage.
    
    # 3. Apply Crypto Policy (Requirement 3.5)
    Set-VpnConnectionIPsecConfiguration -ConnectionName $Name -AuthenticationTransformConstants {algo['windows_hash']}128 -CipherTransformConstants {algo['windows_cipher']} -EncryptionMethod {algo['windows_cipher']} -IntegrityCheckMethod {algo['windows_hash']} -DHGroup Group14 -PfsGroup PFS2048 -Force
    """
    return script
