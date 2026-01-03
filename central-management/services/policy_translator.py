"""
Policy Translator Service

Translates unified IPsec policies to OS-specific configurations
for Windows, Linux (StrongSwan/Libreswan), and macOS.
"""

import json
from typing import Dict, Any, Optional
from jinja2 import Template

from models.policy import (
    Policy, PolicyRule, IPsecMode, EncryptionAlgorithm,
    IntegrityAlgorithm, AuthMethod, DHGroup, IKEVersion
)


class PolicyTranslator:
    """
    Translates unified IPsec policies to platform-specific configurations.
    """
    
    # Algorithm mappings for different platforms
    ENCRYPTION_MAP = {
        'windows': {
            EncryptionAlgorithm.AES128_CBC: 'AES128',
            EncryptionAlgorithm.AES256_CBC: 'AES256',
            EncryptionAlgorithm.AES128_GCM: 'GCMAES128',
            EncryptionAlgorithm.AES256_GCM: 'GCMAES256',
            EncryptionAlgorithm.THREE_DES: '3DES',
        },
        'linux': {
            EncryptionAlgorithm.AES128_CBC: 'aes128',
            EncryptionAlgorithm.AES256_CBC: 'aes256',
            EncryptionAlgorithm.AES128_GCM: 'aes128gcm16',
            EncryptionAlgorithm.AES256_GCM: 'aes256gcm16',
            EncryptionAlgorithm.CHACHA20_POLY1305: 'chacha20poly1305',
            EncryptionAlgorithm.THREE_DES: '3des',
        },
        'macos': {
            EncryptionAlgorithm.AES128_CBC: 'aes128',
            EncryptionAlgorithm.AES256_CBC: 'aes256',
            EncryptionAlgorithm.AES128_GCM: 'aes128-gcm',
            EncryptionAlgorithm.AES256_GCM: 'aes256-gcm',
        }
    }
    
    INTEGRITY_MAP = {
        'windows': {
            IntegrityAlgorithm.SHA1: 'SHA1',
            IntegrityAlgorithm.SHA256: 'SHA256',
            IntegrityAlgorithm.SHA384: 'SHA384',
            IntegrityAlgorithm.MD5: 'MD5',
        },
        'linux': {
            IntegrityAlgorithm.SHA1: 'sha1',
            IntegrityAlgorithm.SHA256: 'sha256',
            IntegrityAlgorithm.SHA384: 'sha384',
            IntegrityAlgorithm.SHA512: 'sha512',
            IntegrityAlgorithm.MD5: 'md5',
        },
        'macos': {
            IntegrityAlgorithm.SHA1: 'sha1',
            IntegrityAlgorithm.SHA256: 'sha2-256',
            IntegrityAlgorithm.SHA384: 'sha2-384',
            IntegrityAlgorithm.SHA512: 'sha2-512',
        }
    }
    
    DH_GROUP_MAP = {
        'windows': {
            DHGroup.DH14: 'DH14',
            DHGroup.DH19: 'ECP256',
            DHGroup.DH20: 'ECP384',
        },
        'linux': {
            DHGroup.DH14: 'modp2048',
            DHGroup.DH15: 'modp3072',
            DHGroup.DH16: 'modp4096',
            DHGroup.DH19: 'ecp256',
            DHGroup.DH20: 'ecp384',
            DHGroup.DH21: 'ecp521',
        },
        'macos': {
            DHGroup.DH14: 'modp2048',
            DHGroup.DH19: 'ecp256',
            DHGroup.DH20: 'ecp384',
        }
    }
    
    def __init__(self):
        self.templates = self._load_templates()
    
    def _load_templates(self) -> Dict[str, Template]:
        """Load Jinja2 templates for each platform."""
        return {
            'linux_strongswan': Template(self._get_strongswan_template()),
            'linux_ipsec_conf': Template(self._get_ipsec_conf_template()),
            'linux_ipsec_secrets': Template(self._get_ipsec_secrets_template()),
            'windows_powershell': Template(self._get_windows_powershell_template()),
            'macos_profile': Template(self._get_macos_profile_template()),
        }
    
    def translate(self, policy: Policy, os_type: str, output_format: str = 'config') -> Dict[str, Any]:
        """
        Translate a policy to OS-specific configuration.
        
        Args:
            policy: The Policy object to translate
            os_type: Target OS (windows, linux_debian, linux_rhel, linux_ubuntu, macos)
            output_format: Output format (config, script)
        
        Returns:
            Dictionary containing the translated configuration
        """
        if os_type.startswith('linux'):
            return self._translate_linux(policy, output_format)
        elif os_type == 'windows':
            return self._translate_windows(policy, output_format)
        elif os_type == 'macos':
            return self._translate_macos(policy, output_format)
        else:
            raise ValueError(f'Unsupported OS type: {os_type}')
    
    def _translate_linux(self, policy: Policy, output_format: str) -> Dict[str, Any]:
        """Translate policy for Linux (StrongSwan)."""
        config = {
            'ipsec.conf': self._generate_ipsec_conf(policy),
            'ipsec.secrets': self._generate_ipsec_secrets(policy),
            'strongswan.conf': self._generate_strongswan_conf(policy),
        }
        
        if output_format == 'script':
            config['install_script'] = self._generate_linux_install_script(policy)
        
        return config
    
    def _translate_windows(self, policy: Policy, output_format: str) -> Dict[str, Any]:
        """Translate policy for Windows."""
        config = {
            'powershell_script': self._generate_windows_script(policy),
            'policy_config': self._generate_windows_policy_config(policy),
        }
        
        return config
    
    def _translate_macos(self, policy: Policy, output_format: str) -> Dict[str, Any]:
        """Translate policy for macOS."""
        config = {
            'vpn_profile': self._generate_macos_profile(policy),
            'racoon_conf': self._generate_racoon_conf(policy),
        }
        
        return config
    
    def _generate_ipsec_conf(self, policy: Policy) -> str:
        """Generate ipsec.conf for StrongSwan."""
        context = self._build_linux_context(policy)
        return self.templates['linux_ipsec_conf'].render(**context)
    
    def _generate_ipsec_secrets(self, policy: Policy) -> str:
        """Generate ipsec.secrets."""
        context = self._build_linux_context(policy)
        return self.templates['linux_ipsec_secrets'].render(**context)
    
    def _generate_strongswan_conf(self, policy: Policy) -> str:
        """Generate strongswan.conf."""
        return f"""# StrongSwan configuration for {policy.name}
charon {{
    load_modular = yes
    plugins {{
        include strongswan.d/charon/*.conf
    }}
    
    # Logging
    filelog {{
        /var/log/charon.log {{
            time_format = %b %e %T
            ike_name = yes
            append = yes
            default = 1
            flush_line = yes
        }}
    }}
    
    # Retransmit settings
    retransmit_timeout = 2.0
    retransmit_tries = 5
    
    # DPD settings
    dpd_delay = {policy.dpd_delay}s
    dpd_timeout = {policy.dpd_timeout}s
}}

include strongswan.d/*.conf
"""
    
    def _generate_windows_script(self, policy: Policy) -> str:
        """Generate PowerShell script for Windows IPsec configuration."""
        context = self._build_windows_context(policy)
        return self.templates['windows_powershell'].render(**context)
    
    def _generate_windows_policy_config(self, policy: Policy) -> Dict[str, Any]:
        """Generate Windows IPsec policy configuration as JSON."""
        enc_map = self.ENCRYPTION_MAP['windows']
        int_map = self.INTEGRITY_MAP['windows']
        dh_map = self.DH_GROUP_MAP['windows']
        
        return {
            'name': policy.name,
            'description': policy.description,
            'ike': {
                'encryption': enc_map.get(policy.ike_encryption, 'AES256'),
                'integrity': int_map.get(policy.ike_integrity, 'SHA256'),
                'dh_group': dh_map.get(policy.ike_dh_group, 'DH14'),
                'lifetime_minutes': policy.ike_lifetime // 60,
            },
            'esp': {
                'encryption': enc_map.get(policy.esp_encryption, 'AES256'),
                'integrity': int_map.get(policy.esp_integrity, 'SHA256'),
                'lifetime_minutes': policy.esp_lifetime // 60,
            },
            'auth_method': 'MachineCertificate' if policy.auth_method == AuthMethod.CERTIFICATE else 'PreSharedKey',
            'rules': [self._rule_to_windows(rule) for rule in policy.rules]
        }
    
    def _generate_macos_profile(self, policy: Policy) -> str:
        """Generate macOS VPN profile (mobileconfig)."""
        context = self._build_macos_context(policy)
        return self.templates['macos_profile'].render(**context)
    
    def _generate_racoon_conf(self, policy: Policy) -> str:
        """Generate racoon.conf for macOS legacy IPsec."""
        enc_map = self.ENCRYPTION_MAP['macos']
        int_map = self.INTEGRITY_MAP['macos']
        
        conf = f"""# Racoon configuration for {policy.name}
# Auto-generated - do not edit manually

path certificate "/etc/racoon/certs";
path pre_shared_key "/etc/racoon/psk.txt";

"""
        for rule in policy.rules:
            if rule.remote_gateway:
                conf += f"""
remote {rule.remote_gateway} {{
    exchange_mode main;
    my_identifier asn1dn;
    peers_identifier asn1dn;
    certificate_type x509 "device-cert.pem" "device-key.pem";
    ca_type x509 "ca-cert.pem";
    verify_cert on;
    
    proposal {{
        encryption_algorithm {enc_map.get(policy.ike_encryption, 'aes256')};
        hash_algorithm {int_map.get(policy.ike_integrity, 'sha256')};
        authentication_method rsasig;
        dh_group {policy.ike_dh_group.value};
    }}
}}

sainfo address {rule.local_subnet or '0.0.0.0/0'} any address {rule.remote_subnet or '0.0.0.0/0'} any {{
    pfs_group {policy.esp_dh_group.value};
    encryption_algorithm {enc_map.get(policy.esp_encryption, 'aes256')};
    authentication_algorithm hmac_{int_map.get(policy.esp_integrity, 'sha256')};
    compression_algorithm deflate;
    lifetime time {policy.esp_lifetime} seconds;
}}
"""
        return conf
    
    def _generate_linux_install_script(self, policy: Policy) -> str:
        """Generate Linux installation script."""
        return f"""#!/bin/bash
# IPsec Configuration Script for {policy.name}
# Auto-generated - backup existing configuration before running

set -e

echo "Installing IPsec configuration..."

# Backup existing configuration
if [ -f /etc/ipsec.conf ]; then
    cp /etc/ipsec.conf /etc/ipsec.conf.backup.$(date +%Y%m%d%H%M%S)
fi

# Write ipsec.conf
cat > /etc/ipsec.conf << 'EOF'
{self._generate_ipsec_conf(policy)}
EOF

# Write ipsec.secrets
cat > /etc/ipsec.secrets << 'EOF'
{self._generate_ipsec_secrets(policy)}
EOF

# Set permissions
chmod 600 /etc/ipsec.secrets

# Restart IPsec service
systemctl restart strongswan || systemctl restart ipsec

echo "IPsec configuration installed successfully!"
"""
    
    def _build_linux_context(self, policy: Policy) -> Dict[str, Any]:
        """Build template context for Linux."""
        enc_map = self.ENCRYPTION_MAP['linux']
        int_map = self.INTEGRITY_MAP['linux']
        dh_map = self.DH_GROUP_MAP['linux']
        
        # Build proposals based on mode
        mode_info = self._get_mode_info(policy.mode)
        
        ike_proposal = f"{enc_map.get(policy.ike_encryption, 'aes256')}-{int_map.get(policy.ike_integrity, 'sha256')}-{dh_map.get(policy.ike_dh_group, 'modp2048')}"
        
        # ESP proposal (only if mode uses ESP)
        esp_proposal = None
        if mode_info['use_esp']:
            esp_proposal = f"{enc_map.get(policy.esp_encryption, 'aes256')}-{int_map.get(policy.esp_integrity, 'sha256')}"
        
        # AH proposal (only if mode uses AH)
        ah_proposal = None
        if mode_info['use_ah']:
            ah_proposal = f"{int_map.get(policy.esp_integrity, 'sha256')}"
        
        return {
            'policy': policy,
            'ike_proposal': ike_proposal,
            'esp_proposal': esp_proposal,
            'ah_proposal': ah_proposal,
            'ike_lifetime': f"{policy.ike_lifetime}s",
            'esp_lifetime': f"{policy.esp_lifetime}s",
            'dpd_delay': f"{policy.dpd_delay}s",
            'dpd_timeout': f"{policy.dpd_timeout}s",
            'auth_method': 'pubkey' if policy.auth_method == AuthMethod.CERTIFICATE else 'psk',
            'ike_version': 'ikev2' if policy.ike_version == IKEVersion.IKEV2 else 'ikev1',
            'mode': mode_info['mode'],
            'use_esp': mode_info['use_esp'],
            'use_ah': mode_info['use_ah'],
        }
    
    def _get_mode_info(self, mode: IPsecMode) -> Dict[str, Any]:
        """
        Get mode-specific information.
        
        Returns:
            Dictionary with mode details (mode, use_esp, use_ah)
        """
        mode_map = {
            IPsecMode.ESP_TUNNEL: {
                'mode': 'tunnel',
                'use_esp': True,
                'use_ah': False,
            },
            IPsecMode.ESP_TRANSPORT: {
                'mode': 'transport',
                'use_esp': True,
                'use_ah': False,
            },
            IPsecMode.AH_TUNNEL: {
                'mode': 'tunnel',
                'use_esp': False,
                'use_ah': True,
            },
            IPsecMode.AH_TRANSPORT: {
                'mode': 'transport',
                'use_esp': False,
                'use_ah': True,
            },
            IPsecMode.ESP_AH_TUNNEL: {
                'mode': 'tunnel',
                'use_esp': True,
                'use_ah': True,
            },
            IPsecMode.ESP_AH_TRANSPORT: {
                'mode': 'transport',
                'use_esp': True,
                'use_ah': True,
            },
        }
        
        return mode_map.get(mode, {
            'mode': 'tunnel',
            'use_esp': True,
            'use_ah': False,
        })
    
    def _build_windows_context(self, policy: Policy) -> Dict[str, Any]:
        """Build template context for Windows."""
        enc_map = self.ENCRYPTION_MAP['windows']
        int_map = self.INTEGRITY_MAP['windows']
        dh_map = self.DH_GROUP_MAP['windows']
        
        mode_info = self._get_mode_info(policy.mode)
        
        return {
            'policy': policy,
            'ike_encryption': enc_map.get(policy.ike_encryption, 'AES256'),
            'ike_integrity': int_map.get(policy.ike_integrity, 'SHA256'),
            'ike_dh_group': dh_map.get(policy.ike_dh_group, 'DH14'),
            'esp_encryption': enc_map.get(policy.esp_encryption, 'AES256'),
            'esp_integrity': int_map.get(policy.esp_integrity, 'SHA256'),
            'ike_lifetime_minutes': policy.ike_lifetime // 60,
            'esp_lifetime_minutes': policy.esp_lifetime // 60,
            'auth_method': 'MachineCertificate' if policy.auth_method == AuthMethod.CERTIFICATE else 'PreSharedKey',
            'rules': policy.rules,
            'mode': mode_info['mode'],
            'use_esp': mode_info['use_esp'],
            'use_ah': mode_info['use_ah'],
        }
    
    def _build_macos_context(self, policy: Policy) -> Dict[str, Any]:
        """Build template context for macOS."""
        return {
            'policy': policy,
            'rules': policy.rules,
            'uuid': self._generate_uuid(),
        }
    
    def _rule_to_windows(self, rule: PolicyRule) -> Dict[str, Any]:
        """Convert a rule to Windows format."""
        return {
            'name': rule.name,
            'local_subnet': rule.local_subnet or 'Any',
            'remote_subnet': rule.remote_subnet or 'Any',
            'remote_gateway': rule.remote_gateway,
            'protocol': rule.protocol or 'Any',
            'local_port': rule.local_port or 'Any',
            'remote_port': rule.remote_port or 'Any',
            'action': 'RequireInRequireOut' if rule.action == 'encrypt' else 'Bypass',
        }
    
    def _generate_uuid(self) -> str:
        """Generate a UUID for macOS profiles."""
        import uuid
        return str(uuid.uuid4()).upper()
    
    def _get_strongswan_template(self) -> str:
        """Return StrongSwan connection configuration template."""
        return """# {{ policy.name }} - StrongSwan Connection
connections {
{% for rule in policy.rules %}
    {{ rule.name }} {
        version = {{ '2' if policy.ike_version.value == 2 else '1' }}
        local_addrs = %any
        remote_addrs = {{ rule.remote_gateway or '%any' }}
        
        local {
            auth = {{ auth_method }}
            {% if auth_method == 'pubkey' %}
            certs = device-cert.pem
            {% endif %}
        }
        
        remote {
            auth = {{ auth_method }}
            {% if rule.remote_id %}
            id = {{ rule.remote_id }}
            {% endif %}
        }
        
        children {
            {{ rule.name }}_child {
                local_ts = {{ rule.local_subnet or '0.0.0.0/0' }}
                remote_ts = {{ rule.remote_subnet or '0.0.0.0/0' }}
                {% if use_esp and use_ah %}
                esp_proposals = {{ esp_proposal }}
                ah_proposals = {{ ah_proposal }}
                {% elif use_esp %}
                esp_proposals = {{ esp_proposal }}
                {% elif use_ah %}
                ah_proposals = {{ ah_proposal }}
                {% endif %}
                mode = {{ mode }}
                start_action = start
                dpd_action = restart
                rekey_time = {{ esp_lifetime }}
            }
        }
        
        proposals = {{ ike_proposal }}
        rekey_time = {{ ike_lifetime }}
        dpd_delay = {{ dpd_delay }}
        dpd_timeout = {{ dpd_timeout }}
    }
{% endfor %}
}
"""
    
    def _get_ipsec_conf_template(self) -> str:
        """Return ipsec.conf template."""
        return """# {{ policy.name }} - IPsec Configuration
# Auto-generated by Unified IPsec Solution

config setup
    charondebug="ike 2, knl 2, cfg 2"
    uniqueids=yes

{% for rule in policy.rules %}
conn {{ rule.name }}
    type={{ mode }}
    authby={{ auth_method }}
    keyexchange={{ ike_version }}
    
    # Phase 1 (IKE)
    ike={{ ike_proposal }}
    ikelifetime={{ ike_lifetime }}
    
    # Phase 2 - IPsec Protocol
    {% if use_esp and use_ah %}
    # ESP + AH combined mode
    esp={{ esp_proposal }}
    ah={{ ah_proposal }}
    {% elif use_esp %}
    # ESP only mode
    esp={{ esp_proposal }}
    {% elif use_ah %}
    # AH only mode
    ah={{ ah_proposal }}
    {% endif %}
    lifetime={{ esp_lifetime }}
    
    # Endpoints
    left=%defaultroute
    leftsubnet={{ rule.local_subnet or '0.0.0.0/0' }}
    {% if auth_method == 'pubkey' %}
    leftcert=device-cert.pem
    {% endif %}
    
    right={{ rule.remote_gateway or '%any' }}
    rightsubnet={{ rule.remote_subnet or '0.0.0.0/0' }}
    {% if rule.remote_id %}
    rightid={{ rule.remote_id }}
    {% endif %}
    
    # DPD
    dpddelay={{ dpd_delay }}
    dpdtimeout={{ dpd_timeout }}
    dpdaction=restart
    
    # Auto-start
    auto=start
    
{% endfor %}
"""
    
    def _get_ipsec_secrets_template(self) -> str:
        """Return ipsec.secrets template."""
        return """# {{ policy.name }} - IPsec Secrets
# Auto-generated by Unified IPsec Solution

{% if auth_method == 'pubkey' %}
: RSA device-key.pem
{% else %}
{% for rule in policy.rules %}
{% if rule.remote_gateway and policy.psk_value %}
{{ rule.remote_gateway }} : PSK "{{ policy.psk_value }}"
{% endif %}
{% endfor %}
{% endif %}
"""
    
    def _get_windows_powershell_template(self) -> str:
        """Return Windows PowerShell configuration template."""
        return """# {{ policy.name }} - Windows IPsec Configuration
# Auto-generated by Unified IPsec Solution
# Run as Administrator

$ErrorActionPreference = "Stop"

Write-Host "Configuring IPsec policy: {{ policy.name }}"

# Remove existing rules with same name
Get-NetIPsecRule -DisplayName "{{ policy.name }}*" -ErrorAction SilentlyContinue | Remove-NetIPsecRule

# Create Phase 1 (IKE/Main Mode) Crypto Set
$phase1CryptoSet = New-NetIPsecPhase1CryptoSet -DisplayName "{{ policy.name }}_Phase1" `
    -Proposal (New-NetIPsecPhase1CryptoProposal `
        -Encryption {{ ike_encryption }} `
        -Hash {{ ike_integrity }} `
        -KeyExchange {{ ike_dh_group }}) `
    -Force

# Create Phase 2 (ESP/Quick Mode) Crypto Set  
$phase2CryptoSet = New-NetIPsecPhase2CryptoSet -DisplayName "{{ policy.name }}_Phase2" `
    -Proposal (New-NetIPsecPhase2CryptoProposal `
        -Encryption {{ esp_encryption }} `
        -Hash {{ esp_integrity }}) `
    -Force

# Create Authentication Set
{% if auth_method == 'MachineCertificate' %}
$authSet = New-NetIPsecPhase1AuthSet -DisplayName "{{ policy.name }}_Auth" `
    -Proposal (New-NetIPsecAuthProposal -Machine -Cert -Authority "CN=IPsec CA") `
    -Force
{% else %}
$authSet = New-NetIPsecPhase1AuthSet -DisplayName "{{ policy.name }}_Auth" `
    -Proposal (New-NetIPsecAuthProposal -Machine -PreSharedKey "{{ policy.psk_value }}") `
    -Force
{% endif %}

{% for rule in rules %}
# Create IPsec Rule: {{ rule.name }}
New-NetIPsecRule -DisplayName "{{ policy.name }}_{{ rule.name }}" `
    -Mode {{ mode.capitalize() }} `
    -InboundSecurity Require `
    -OutboundSecurity Require `
    {% if rule.local_subnet != 'Any' %}
    -LocalAddress {{ rule.local_subnet }} `
    {% endif %}
    {% if rule.remote_subnet != 'Any' %}
    -RemoteAddress {{ rule.remote_subnet }} `
    {% endif %}
    {% if rule.remote_gateway %}
    -RemoteTunnelEndpoint {{ rule.remote_gateway }} `
    {% endif %}
    -Phase1AuthSet $authSet.Name `
    -Phase1CryptoSet $phase1CryptoSet.Name `
    -Phase2CryptoSet $phase2CryptoSet.Name `
    -KeyModule IKEv{{ policy.ike_version.value }} `
    -Enabled True `
    -Force

{% endfor %}

# Configure Firewall Rules for IPsec
New-NetFirewallRule -DisplayName "{{ policy.name }}_IKE_UDP500" `
    -Direction Inbound -Protocol UDP -LocalPort 500 -Action Allow -Enabled True -Force
New-NetFirewallRule -DisplayName "{{ policy.name }}_IKE_UDP4500" `
    -Direction Inbound -Protocol UDP -LocalPort 4500 -Action Allow -Enabled True -Force
{% if use_esp %}
New-NetFirewallRule -DisplayName "{{ policy.name }}_ESP" `
    -Direction Inbound -Protocol 50 -Action Allow -Enabled True -Force
{% endif %}
{% if use_ah %}
New-NetFirewallRule -DisplayName "{{ policy.name }}_AH" `
    -Direction Inbound -Protocol 51 -Action Allow -Enabled True -Force
{% endif %}

Write-Host "IPsec configuration complete!"
Write-Host "Mode: {{ mode.upper() }} | ESP: {{ use_esp }} | AH: {{ use_ah }}"
"""
    
    def _get_macos_profile_template(self) -> str:
        """Return macOS configuration profile template."""
        return """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>PayloadContent</key>
    <array>
        <dict>
            <key>PayloadType</key>
            <string>com.apple.vpn.managed</string>
            <key>PayloadIdentifier</key>
            <string>com.unified-ipsec.vpn.{{ policy.name }}</string>
            <key>PayloadUUID</key>
            <string>{{ uuid }}</string>
            <key>PayloadDisplayName</key>
            <string>{{ policy.name }}</string>
            <key>PayloadDescription</key>
            <string>{{ policy.description or 'IPsec VPN Configuration' }}</string>
            <key>PayloadVersion</key>
            <integer>1</integer>
            
            <key>VPNType</key>
            <string>IPSec</string>
            <key>VPNSubType</key>
            <string></string>
            
            <key>IPSec</key>
            <dict>
                <key>AuthenticationMethod</key>
                <string>{{ 'Certificate' if policy.auth_method.value == 'certificate' else 'SharedSecret' }}</string>
                <key>LocalIdentifier</key>
                <string></string>
                <key>LocalIdentifierType</key>
                <string>KeyID</string>
                {% if policy.auth_method.value != 'certificate' %}
                <key>SharedSecret</key>
                <string>{{ policy.psk_value }}</string>
                {% endif %}
                <key>XAuthEnabled</key>
                <integer>0</integer>
            </dict>
            
            {% for rule in rules %}
            <key>RemoteAddress</key>
            <string>{{ rule.remote_gateway }}</string>
            {% endfor %}
            
            <key>UserDefinedName</key>
            <string>{{ policy.name }}</string>
        </dict>
    </array>
    
    <key>PayloadDisplayName</key>
    <string>{{ policy.name }} VPN</string>
    <key>PayloadIdentifier</key>
    <string>com.unified-ipsec.profile.{{ policy.name }}</string>
    <key>PayloadType</key>
    <string>Configuration</string>
    <key>PayloadUUID</key>
    <string>{{ uuid }}</string>
    <key>PayloadVersion</key>
    <integer>1</integer>
</dict>
</plist>
"""
