"""
Unit tests for Central Management API
"""

import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

# Test fixtures and configuration
@pytest.fixture
def app():
    """Create test application."""
    from central_management.app import create_app
    
    app = create_app({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'JWT_SECRET_KEY': 'test-secret-key',
        'SECRET_KEY': 'test-secret'
    })
    
    with app.app_context():
        from central_management.database import db
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    """Get authentication headers."""
    # Create test user
    response = client.post('/api/auth/register', json={
        'username': 'testuser',
        'email': 'test@example.com',
        'password': 'TestPass123!'
    })
    
    # Login
    response = client.post('/api/auth/login', json={
        'username': 'testuser',
        'password': 'TestPass123!'
    })
    data = json.loads(response.data)
    
    return {'Authorization': f'Bearer {data["access_token"]}'}


class TestAuthentication:
    """Test authentication endpoints."""
    
    def test_register_user(self, client):
        """Test user registration."""
        response = client.post('/api/auth/register', json={
            'username': 'newuser',
            'email': 'new@example.com',
            'password': 'SecurePass123!'
        })
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'user_id' in data
    
    def test_register_duplicate_username(self, client):
        """Test duplicate username registration."""
        # First registration
        client.post('/api/auth/register', json={
            'username': 'duplicate',
            'email': 'first@example.com',
            'password': 'Password123!'
        })
        
        # Second registration with same username
        response = client.post('/api/auth/register', json={
            'username': 'duplicate',
            'email': 'second@example.com',
            'password': 'Password123!'
        })
        
        assert response.status_code == 400
    
    def test_login_success(self, client):
        """Test successful login."""
        # Register
        client.post('/api/auth/register', json={
            'username': 'logintest',
            'email': 'login@example.com',
            'password': 'Password123!'
        })
        
        # Login
        response = client.post('/api/auth/login', json={
            'username': 'logintest',
            'password': 'Password123!'
        })
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'access_token' in data
        assert 'refresh_token' in data
    
    def test_login_invalid_credentials(self, client):
        """Test login with invalid credentials."""
        response = client.post('/api/auth/login', json={
            'username': 'nonexistent',
            'password': 'wrongpassword'
        })
        
        assert response.status_code == 401
    
    def test_token_refresh(self, client):
        """Test token refresh."""
        # Register and login
        client.post('/api/auth/register', json={
            'username': 'refreshtest',
            'email': 'refresh@example.com',
            'password': 'Password123!'
        })
        
        login_response = client.post('/api/auth/login', json={
            'username': 'refreshtest',
            'password': 'Password123!'
        })
        tokens = json.loads(login_response.data)
        
        # Refresh token
        response = client.post('/api/auth/refresh', headers={
            'Authorization': f'Bearer {tokens["refresh_token"]}'
        })
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'access_token' in data


class TestDevices:
    """Test device management endpoints."""
    
    def test_register_device(self, client, auth_headers):
        """Test device registration."""
        response = client.post('/api/devices/register', 
            json={
                'hostname': 'test-device',
                'platform': 'linux',
                'os_version': '22.04',
                'agent_version': '1.0.0'
            },
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'device_id' in data
    
    def test_list_devices(self, client, auth_headers):
        """Test listing devices."""
        # Register a device first
        client.post('/api/devices/register',
            json={
                'hostname': 'list-test-device',
                'platform': 'windows'
            },
            headers=auth_headers
        )
        
        # List devices
        response = client.get('/api/devices', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, list)
        assert len(data) >= 1
    
    def test_get_device(self, client, auth_headers):
        """Test getting a specific device."""
        # Register device
        reg_response = client.post('/api/devices/register',
            json={
                'hostname': 'get-test-device',
                'platform': 'macos'
            },
            headers=auth_headers
        )
        device_id = json.loads(reg_response.data)['device_id']
        
        # Get device
        response = client.get(f'/api/devices/{device_id}', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['hostname'] == 'get-test-device'
    
    def test_update_device(self, client, auth_headers):
        """Test updating a device."""
        # Register device
        reg_response = client.post('/api/devices/register',
            json={
                'hostname': 'update-test-device',
                'platform': 'linux'
            },
            headers=auth_headers
        )
        device_id = json.loads(reg_response.data)['device_id']
        
        # Update device
        response = client.put(f'/api/devices/{device_id}',
            json={'location': 'Data Center 1'},
            headers=auth_headers
        )
        
        assert response.status_code == 200
    
    def test_delete_device(self, client, auth_headers):
        """Test deleting a device."""
        # Register device
        reg_response = client.post('/api/devices/register',
            json={
                'hostname': 'delete-test-device',
                'platform': 'linux'
            },
            headers=auth_headers
        )
        device_id = json.loads(reg_response.data)['device_id']
        
        # Delete device
        response = client.delete(f'/api/devices/{device_id}', headers=auth_headers)
        
        assert response.status_code == 200
        
        # Verify deletion
        get_response = client.get(f'/api/devices/{device_id}', headers=auth_headers)
        assert get_response.status_code == 404


class TestTunnels:
    """Test tunnel management endpoints."""
    
    @pytest.fixture
    def device_id(self, client, auth_headers):
        """Create a test device."""
        response = client.post('/api/devices/register',
            json={
                'hostname': 'tunnel-test-device',
                'platform': 'linux'
            },
            headers=auth_headers
        )
        return json.loads(response.data)['device_id']
    
    def test_create_tunnel(self, client, auth_headers, device_id):
        """Test creating a tunnel."""
        response = client.post('/api/tunnels',
            json={
                'name': 'test-tunnel',
                'local_device_id': device_id,
                'remote_address': '203.0.113.1',
                'remote_id': 'gateway.example.com',
                'local_subnets': ['10.0.0.0/24'],
                'remote_subnets': ['10.1.0.0/24']
            },
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'tunnel_id' in data
    
    def test_list_tunnels(self, client, auth_headers, device_id):
        """Test listing tunnels."""
        # Create tunnel
        client.post('/api/tunnels',
            json={
                'name': 'list-test-tunnel',
                'local_device_id': device_id,
                'remote_address': '203.0.113.2'
            },
            headers=auth_headers
        )
        
        # List tunnels
        response = client.get('/api/tunnels', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, list)
    
    def test_get_tunnel_status(self, client, auth_headers, device_id):
        """Test getting tunnel status."""
        # Create tunnel
        create_response = client.post('/api/tunnels',
            json={
                'name': 'status-test-tunnel',
                'local_device_id': device_id,
                'remote_address': '203.0.113.3'
            },
            headers=auth_headers
        )
        tunnel_id = json.loads(create_response.data)['tunnel_id']
        
        # Get status
        response = client.get(f'/api/tunnels/{tunnel_id}/status', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'status' in data


class TestPolicies:
    """Test policy management endpoints."""
    
    def test_create_policy(self, client, auth_headers):
        """Test creating a policy."""
        response = client.post('/api/policies',
            json={
                'name': 'test-policy',
                'description': 'Test policy',
                'rules': [
                    {
                        'action': 'encrypt',
                        'source': '10.0.0.0/24',
                        'destination': '10.1.0.0/24',
                        'protocol': 'any'
                    }
                ]
            },
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'policy_id' in data
    
    def test_list_policies(self, client, auth_headers):
        """Test listing policies."""
        response = client.get('/api/policies', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, list)
    
    def test_assign_policy_to_device(self, client, auth_headers):
        """Test assigning policy to device."""
        # Create device
        device_response = client.post('/api/devices/register',
            json={'hostname': 'policy-device', 'platform': 'linux'},
            headers=auth_headers
        )
        device_id = json.loads(device_response.data)['device_id']
        
        # Create policy
        policy_response = client.post('/api/policies',
            json={'name': 'assign-test-policy', 'rules': []},
            headers=auth_headers
        )
        policy_id = json.loads(policy_response.data)['policy_id']
        
        # Assign policy
        response = client.post(f'/api/policies/{policy_id}/assign',
            json={'device_id': device_id},
            headers=auth_headers
        )
        
        assert response.status_code == 200


class TestCertificates:
    """Test certificate management endpoints."""
    
    def test_create_ca_certificate(self, client, auth_headers):
        """Test creating a CA certificate."""
        response = client.post('/api/certificates/ca',
            json={
                'name': 'Test CA',
                'common_name': 'Test Root CA',
                'organization': 'Test Org',
                'validity_days': 365,
                'key_size': 2048
            },
            headers=auth_headers
        )
        
        assert response.status_code == 201
        data = json.loads(response.data)
        assert 'certificate_id' in data
    
    def test_list_certificates(self, client, auth_headers):
        """Test listing certificates."""
        response = client.get('/api/certificates', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, list)
    
    def test_get_expiring_certificates(self, client, auth_headers):
        """Test getting expiring certificates."""
        response = client.get('/api/certificates/expiring?days=30', headers=auth_headers)
        
        assert response.status_code == 200


class TestMonitoring:
    """Test monitoring endpoints."""
    
    def test_get_system_health(self, client, auth_headers):
        """Test getting system health."""
        response = client.get('/api/monitoring/health', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert 'status' in data
    
    def test_get_metrics(self, client, auth_headers):
        """Test getting metrics."""
        response = client.get('/api/monitoring/metrics', headers=auth_headers)
        
        assert response.status_code == 200
    
    def test_get_alerts(self, client, auth_headers):
        """Test getting alerts."""
        response = client.get('/api/monitoring/alerts', headers=auth_headers)
        
        assert response.status_code == 200
        data = json.loads(response.data)
        assert isinstance(data, list)


class TestPolicyTranslator:
    """Test policy translation service."""
    
    def test_translate_to_strongswan(self):
        """Test translating policy to StrongSwan format."""
        from central_management.services.policy_translator import PolicyTranslator
        
        translator = PolicyTranslator()
        
        policy = {
            'name': 'test-policy',
            'tunnel_name': 'test-tunnel',
            'local_id': 'local.example.com',
            'remote_id': 'remote.example.com',
            'remote_address': '203.0.113.1',
            'local_subnets': ['10.0.0.0/24'],
            'remote_subnets': ['10.1.0.0/24'],
            'ike_encryption': 'aes256',
            'ike_integrity': 'sha256',
            'ike_dh_group': 14
        }
        
        result = translator.translate(policy, 'strongswan')
        
        assert 'ipsec.conf' in result
        assert 'test-tunnel' in result['ipsec.conf']
    
    def test_translate_to_windows(self):
        """Test translating policy to Windows format."""
        from central_management.services.policy_translator import PolicyTranslator
        
        translator = PolicyTranslator()
        
        policy = {
            'name': 'test-policy',
            'tunnel_name': 'test-tunnel',
            'local_id': 'local.example.com',
            'remote_id': 'remote.example.com',
            'remote_address': '203.0.113.1',
            'local_subnets': ['10.0.0.0/24'],
            'remote_subnets': ['10.1.0.0/24']
        }
        
        result = translator.translate(policy, 'windows')
        
        assert result is not None


class TestCertificateManager:
    """Test certificate management service."""
    
    def test_generate_key_pair(self):
        """Test key pair generation."""
        from central_management.services.certificate_manager import CertificateManager
        
        manager = CertificateManager()
        
        private_key, public_key = manager.generate_key_pair(key_size=2048)
        
        assert private_key is not None
        assert public_key is not None
    
    def test_create_self_signed_ca(self):
        """Test self-signed CA creation."""
        from central_management.services.certificate_manager import CertificateManager
        
        manager = CertificateManager()
        
        cert, key = manager.create_ca_certificate(
            common_name='Test CA',
            organization='Test Org',
            validity_days=365
        )
        
        assert cert is not None
        assert key is not None
    
    def test_sign_certificate_request(self):
        """Test CSR signing."""
        from central_management.services.certificate_manager import CertificateManager
        
        manager = CertificateManager()
        
        # Create CA
        ca_cert, ca_key = manager.create_ca_certificate(
            common_name='Test CA',
            validity_days=365
        )
        
        # Create CSR
        csr, client_key = manager.create_csr(
            common_name='client.example.com'
        )
        
        # Sign CSR
        client_cert = manager.sign_csr(
            csr=csr,
            ca_cert=ca_cert,
            ca_key=ca_key,
            validity_days=30
        )
        
        assert client_cert is not None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
