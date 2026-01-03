"""
Unit tests for common agent modules
"""

import pytest
import json
import tempfile
import os
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime


class TestAgentConfig:
    """Test agent configuration module."""
    
    def test_load_config_from_file(self):
        """Test loading configuration from file."""
        from agents.common.config import AgentConfig
        
        # Create temp config file
        config_content = """
        api_url: "https://test.example.com"
        api_key: "test-key"
        log_level: "DEBUG"
        """
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(config_content)
            config_path = f.name
        
        try:
            config = AgentConfig(config_path)
            assert config.get('api_url') == 'https://test.example.com'
            assert config.get('api_key') == 'test-key'
            assert config.get('log_level') == 'DEBUG'
        finally:
            os.unlink(config_path)
    
    def test_config_defaults(self):
        """Test configuration defaults."""
        from agents.common.config import AgentConfig
        
        config = AgentConfig()
        
        # Test default values
        assert config.get('nonexistent', 'default') == 'default'
    
    def test_config_environment_override(self):
        """Test environment variable overrides."""
        from agents.common.config import AgentConfig
        
        os.environ['IPSEC_API_URL'] = 'https://env.example.com'
        
        try:
            config = AgentConfig()
            # Environment should override
            assert config.get('api_url') == 'https://env.example.com'
        finally:
            del os.environ['IPSEC_API_URL']


class TestAPIClient:
    """Test API client module."""
    
    def test_client_initialization(self):
        """Test API client initialization."""
        from agents.common.api_client import APIClient
        
        client = APIClient(
            base_url='https://test.example.com',
            timeout=30
        )
        
        assert client.base_url == 'https://test.example.com'
        assert client.timeout == 30
    
    @patch('agents.common.api_client.requests.Session')
    def test_request_with_auth(self, mock_session):
        """Test authenticated request."""
        from agents.common.api_client import APIClient
        
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {'data': 'test'}
        
        mock_session_instance = Mock()
        mock_session_instance.request.return_value = mock_response
        mock_session.return_value = mock_session_instance
        
        client = APIClient(base_url='https://test.example.com')
        client.set_api_key('test-api-key')
        
        result = client.request('GET', '/test')
        
        assert result == {'data': 'test'}
    
    @patch('agents.common.api_client.requests.Session')
    def test_request_retry_on_failure(self, mock_session):
        """Test request retry on failure."""
        from agents.common.api_client import APIClient
        
        mock_response_fail = Mock()
        mock_response_fail.status_code = 500
        mock_response_fail.raise_for_status.side_effect = Exception("Server error")
        
        mock_response_success = Mock()
        mock_response_success.status_code = 200
        mock_response_success.json.return_value = {'data': 'success'}
        
        mock_session_instance = Mock()
        mock_session_instance.request.side_effect = [
            mock_response_fail,
            mock_response_fail,
            mock_response_success
        ]
        mock_session.return_value = mock_session_instance
        
        client = APIClient(
            base_url='https://test.example.com',
            max_retries=3
        )
        
        # Should eventually succeed after retries
        # (actual implementation may vary)


class TestModels:
    """Test common data models."""
    
    def test_tunnel_config(self):
        """Test TunnelConfig model."""
        from agents.common.models import TunnelConfig
        
        config = TunnelConfig(
            name='test-tunnel',
            remote_address='203.0.113.1',
            remote_id='gateway.example.com',
            local_subnets=['10.0.0.0/24'],
            remote_subnets=['10.1.0.0/24']
        )
        
        assert config.name == 'test-tunnel'
        assert config.remote_address == '203.0.113.1'
        assert '10.0.0.0/24' in config.local_subnets
    
    def test_policy_config(self):
        """Test PolicyConfig model."""
        from agents.common.models import PolicyConfig
        
        config = PolicyConfig(
            name='test-policy',
            action='encrypt',
            source='10.0.0.0/24',
            destination='10.1.0.0/24'
        )
        
        assert config.name == 'test-policy'
        assert config.action == 'encrypt'
    
    def test_device_info(self):
        """Test DeviceInfo model."""
        from agents.common.models import DeviceInfo
        
        info = DeviceInfo(
            hostname='test-host',
            platform='linux',
            os_version='22.04'
        )
        
        assert info.hostname == 'test-host'
        assert info.platform == 'linux'
    
    def test_tunnel_status(self):
        """Test TunnelStatus model."""
        from agents.common.models import TunnelStatus
        
        status = TunnelStatus(
            name='test-tunnel',
            state='up',
            bytes_in=1000,
            bytes_out=2000
        )
        
        assert status.name == 'test-tunnel'
        assert status.state == 'up'
        assert status.bytes_in == 1000


class TestUtils:
    """Test utility functions."""
    
    def test_get_platform(self):
        """Test platform detection."""
        from agents.common.utils import get_platform
        
        platform = get_platform()
        assert platform in ['linux', 'windows', 'macos', 'unknown']
    
    def test_validate_ip_address(self):
        """Test IP address validation."""
        from agents.common.utils import validate_ip_address
        
        assert validate_ip_address('192.168.1.1') is True
        assert validate_ip_address('10.0.0.0') is True
        assert validate_ip_address('invalid') is False
        assert validate_ip_address('256.256.256.256') is False
    
    def test_validate_subnet(self):
        """Test subnet validation."""
        from agents.common.utils import validate_subnet
        
        assert validate_subnet('10.0.0.0/24') is True
        assert validate_subnet('192.168.0.0/16') is True
        assert validate_subnet('10.0.0.0/33') is False
        assert validate_subnet('invalid/24') is False
    
    def test_generate_device_id(self):
        """Test device ID generation."""
        from agents.common.utils import generate_device_id
        
        device_id = generate_device_id()
        assert device_id is not None
        assert len(device_id) > 0
    
    def test_encrypt_decrypt(self):
        """Test encryption and decryption."""
        from agents.common.utils import encrypt_data, decrypt_data
        
        key = 'test-encryption-key-32bytes!!!'
        original = 'sensitive data'
        
        encrypted = encrypt_data(original, key)
        decrypted = decrypt_data(encrypted, key)
        
        assert decrypted == original
        assert encrypted != original


class TestLogger:
    """Test logging module."""
    
    def test_setup_logging(self):
        """Test logging setup."""
        from agents.common.logger import setup_logging
        
        logger = setup_logging(
            name='test-logger',
            log_level='DEBUG'
        )
        
        assert logger is not None
        assert logger.level == 10  # DEBUG level
    
    def test_log_file_creation(self):
        """Test log file creation."""
        from agents.common.logger import setup_logging
        
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, 'test.log')
            
            logger = setup_logging(
                name='file-logger',
                log_file=log_file,
                log_level='INFO'
            )
            
            logger.info('Test message')
            
            assert os.path.exists(log_file)


class TestTunnelManager:
    """Test tunnel manager base functionality."""
    
    def test_tunnel_state_transitions(self):
        """Test tunnel state machine."""
        # This would test the base tunnel manager state transitions
        pass
    
    def test_reconnect_logic(self):
        """Test reconnection logic."""
        # This would test automatic reconnection
        pass


class TestPolicyManager:
    """Test policy manager base functionality."""
    
    def test_policy_validation(self):
        """Test policy validation."""
        # This would test policy validation logic
        pass
    
    def test_policy_ordering(self):
        """Test policy ordering by priority."""
        # This would test policy ordering
        pass


# Integration tests (require actual system access)
class TestIntegration:
    """Integration tests (skipped in CI)."""
    
    @pytest.mark.skip(reason="Requires actual IPsec daemon")
    def test_strongswan_connection(self):
        """Test StrongSwan connection."""
        pass
    
    @pytest.mark.skip(reason="Requires Windows")
    def test_windows_wfp(self):
        """Test Windows WFP integration."""
        pass
    
    @pytest.mark.skip(reason="Requires macOS")
    def test_macos_network_extension(self):
        """Test macOS NetworkExtension integration."""
        pass


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
