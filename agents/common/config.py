"""
Agent Configuration Module

Handles loading and managing agent configuration.
"""

import os
import platform
from pathlib import Path
from typing import Dict, Any, Optional

import yaml


class AgentConfig:
    """
    Configuration manager for IPsec agents.
    """
    
    # Default configuration paths by platform
    DEFAULT_CONFIG_PATHS = {
        'Windows': 'C:\\ProgramData\\UnifiedIPsec\\config\\agent-config.yaml',
        'Linux': '/etc/unified-ipsec/agent-config.yaml',
        'Darwin': '/Library/Application Support/UnifiedIPsec/agent-config.yaml'
    }
    
    DEFAULT_CONFIG = {
        'agent': {
            'id': None,  # Auto-generated on first run
            'name': None,  # Hostname by default
            'heartbeat_interval': 60,  # seconds
            'config_sync_interval': 300,  # seconds
            'log_level': 'INFO'
        },
        'server': {
            'url': 'https://localhost:8443',
            'api_version': 'v1',
            'verify_ssl': True,
            'ca_cert': None,
            'timeout': 30
        },
        'ipsec': {
            'backend': 'auto',  # auto, strongswan, libreswan, native
            'config_dir': None,  # Platform-specific default
            'cert_dir': None,
            'auto_start': True,
            'reconnect_delay': 10
        },
        'monitoring': {
            'enabled': True,
            'metrics_interval': 60,
            'collect_traffic_stats': True
        }
    }
    
    def __init__(self, config_path: str = None):
        """
        Initialize agent configuration.
        
        Args:
            config_path: Path to configuration file
        """
        self.platform = platform.system()
        self.config_path = config_path or self._get_default_config_path()
        self._config = self._load_config()
        
        # Set platform-specific defaults
        self._set_platform_defaults()
    
    def _get_default_config_path(self) -> str:
        """Get default configuration path for current platform."""
        return self.DEFAULT_CONFIG_PATHS.get(self.platform, '/etc/unified-ipsec/agent-config.yaml')
    
    def _load_config(self) -> Dict[str, Any]:
        """Load configuration from file or use defaults."""
        config = self.DEFAULT_CONFIG.copy()
        
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, 'r') as f:
                    file_config = yaml.safe_load(f)
                    if file_config:
                        config = self._deep_merge(config, file_config)
            except Exception as e:
                print(f"Warning: Could not load config file: {e}")
        
        # Override with environment variables
        config = self._apply_env_overrides(config)
        
        return config
    
    def _deep_merge(self, base: Dict, override: Dict) -> Dict:
        """Deep merge two dictionaries."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result
    
    def _apply_env_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """Apply environment variable overrides."""
        env_mappings = {
            'IPSEC_SERVER_URL': ('server', 'url'),
            'IPSEC_AGENT_ID': ('agent', 'id'),
            'IPSEC_AGENT_NAME': ('agent', 'name'),
            'IPSEC_API_KEY': ('server', 'api_key'),
            'IPSEC_LOG_LEVEL': ('agent', 'log_level'),
            'IPSEC_VERIFY_SSL': ('server', 'verify_ssl'),
        }
        
        for env_var, path in env_mappings.items():
            value = os.environ.get(env_var)
            if value:
                section, key = path
                if section not in config:
                    config[section] = {}
                # Handle boolean values
                if value.lower() in ('true', 'false'):
                    value = value.lower() == 'true'
                config[section][key] = value
        
        return config
    
    def _set_platform_defaults(self) -> None:
        """Set platform-specific default values."""
        if self.platform == 'Windows':
            if not self._config['ipsec'].get('config_dir'):
                self._config['ipsec']['config_dir'] = 'C:\\ProgramData\\UnifiedIPsec'
            if not self._config['ipsec'].get('cert_dir'):
                self._config['ipsec']['cert_dir'] = 'C:\\ProgramData\\UnifiedIPsec\\certs'
            if self._config['ipsec'].get('backend') == 'auto':
                self._config['ipsec']['backend'] = 'native'
                
        elif self.platform == 'Linux':
            if not self._config['ipsec'].get('config_dir'):
                self._config['ipsec']['config_dir'] = '/etc/ipsec.d'
            if not self._config['ipsec'].get('cert_dir'):
                self._config['ipsec']['cert_dir'] = '/etc/ipsec.d/certs'
            if self._config['ipsec'].get('backend') == 'auto':
                # Detect available backend
                if os.path.exists('/usr/sbin/strongswan'):
                    self._config['ipsec']['backend'] = 'strongswan'
                elif os.path.exists('/usr/sbin/ipsec'):
                    self._config['ipsec']['backend'] = 'libreswan'
                else:
                    self._config['ipsec']['backend'] = 'strongswan'
                    
        elif self.platform == 'Darwin':  # macOS
            if not self._config['ipsec'].get('config_dir'):
                self._config['ipsec']['config_dir'] = '/Library/Application Support/UnifiedIPsec'
            if not self._config['ipsec'].get('cert_dir'):
                self._config['ipsec']['cert_dir'] = '/Library/Application Support/UnifiedIPsec/certs'
            if self._config['ipsec'].get('backend') == 'auto':
                self._config['ipsec']['backend'] = 'native'
        
        # Set agent name to hostname if not specified
        if not self._config['agent'].get('name'):
            self._config['agent']['name'] = platform.node()
    
    def get(self, *keys, default=None) -> Any:
        """
        Get configuration value by key path.
        
        Args:
            *keys: Key path (e.g., 'server', 'url')
            default: Default value if not found
        
        Returns:
            Configuration value
        """
        value = self._config
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        return value
    
    def set(self, *keys_and_value) -> None:
        """
        Set configuration value by key path.
        
        Args:
            *keys_and_value: Key path followed by value
        """
        if len(keys_and_value) < 2:
            raise ValueError("Must provide at least one key and a value")
        
        keys = keys_and_value[:-1]
        value = keys_and_value[-1]
        
        target = self._config
        for key in keys[:-1]:
            if key not in target:
                target[key] = {}
            target = target[key]
        target[keys[-1]] = value
    
    def save(self) -> None:
        """Save current configuration to file."""
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        with open(self.config_path, 'w') as f:
            yaml.dump(self._config, f, default_flow_style=False)
    
    @property
    def server_url(self) -> str:
        """Get server URL."""
        return self.get('server', 'url')
    
    @property
    def api_key(self) -> Optional[str]:
        """Get API key."""
        return self.get('server', 'api_key')
    
    @property
    def agent_id(self) -> Optional[str]:
        """Get agent ID."""
        return self.get('agent', 'id')
    
    @property
    def agent_name(self) -> str:
        """Get agent name."""
        return self.get('agent', 'name') or platform.node()
    
    @property
    def ipsec_backend(self) -> str:
        """Get IPsec backend."""
        return self.get('ipsec', 'backend')
    
    @property
    def config_dir(self) -> str:
        """Get IPsec configuration directory."""
        return self.get('ipsec', 'config_dir')
    
    @property
    def cert_dir(self) -> str:
        """Get certificate directory."""
        return self.get('ipsec', 'cert_dir')
    
    def to_dict(self) -> Dict[str, Any]:
        """Get full configuration as dictionary."""
        return self._config.copy()
    
    def __repr__(self) -> str:
        return f"AgentConfig(platform={self.platform}, backend={self.ipsec_backend})"
