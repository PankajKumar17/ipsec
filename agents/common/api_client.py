"""
API Client Module

HTTP client for communicating with the central management server.
"""

import json
import time
import logging
from typing import Dict, Any, List, Optional
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


class APIClient:
    """
    HTTP client for central management server API.
    """
    
    def __init__(
        self,
        server_url: str,
        api_key: str = None,
        api_version: str = 'v1',
        verify_ssl: bool = True,
        ca_cert: str = None,
        timeout: int = 30
    ):
        """
        Initialize API client.
        
        Args:
            server_url: Base URL of the server
            api_key: API key for authentication
            api_version: API version
            verify_ssl: Whether to verify SSL certificates
            ca_cert: Path to CA certificate
            timeout: Request timeout in seconds
        """
        self.server_url = server_url.rstrip('/')
        self.api_key = api_key
        self.api_version = api_version
        self.verify_ssl = ca_cert if ca_cert else verify_ssl
        self.timeout = timeout
        
        # Create session with retry configuration
        self.session = self._create_session()
    
    def _create_session(self) -> requests.Session:
        """Create HTTP session with retry logic."""
        session = requests.Session()

        # Disable loading of .netrc / env proxies to avoid crashes in requests utils
        session.trust_env = False
        session.auth = None
        
        # Configure retries
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["HEAD", "GET", "POST", "PUT", "DELETE", "OPTIONS"]
        )
        
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        
        # Set default headers
        session.headers.update({
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'User-Agent': 'UnifiedIPsec-Agent/1.0'
        })
        
        if self.api_key:
            session.headers['X-API-Key'] = self.api_key
        
        return session
    
    def _build_url(self, endpoint: str) -> str:
        """Build full URL for an endpoint."""
        return urljoin(self.server_url, f'/api/{self.api_version}/{endpoint.lstrip("/")}')
    
    def _request(
        self,
        method: str,
        endpoint: str,
        data: Dict = None,
        params: Dict = None
    ) -> Dict[str, Any]:
        """
        Make HTTP request.
        
        Args:
            method: HTTP method
            endpoint: API endpoint
            data: Request body
            params: Query parameters
        
        Returns:
            Response data as dictionary
        """
        url = self._build_url(endpoint)
        try:
            # First attempt using requests
            response = self.session.request(
                method=method,
                url=url,
                json=data,
                params=params,
                verify=self.verify_ssl,
                timeout=self.timeout,
                headers={'Connection': 'close'}
            )
            response.raise_for_status()
            return response.json()
        except Exception as primary_error:
            logger.warning(f"Primary HTTP client failed ({primary_error}); falling back to raw http.client")
            # Fallback using http.client to avoid crashes in requests stack
            from http.client import HTTPConnection
            from urllib.parse import urlparse
            try:
                parsed = urlparse(url)
                scheme = parsed.scheme
                if scheme != 'http':
                    raise APIError("Raw fallback supports only http")
                host = parsed.hostname
                port = parsed.port or 80
                path = parsed.path or '/'
                if parsed.query:
                    path = path + '?' + parsed.query
                body = json.dumps(data or {}) if method.upper() != 'GET' else None
                headers = {
                    'Content-Type': 'application/json',
                    'Accept': 'application/json',
                    'Connection': 'close'
                }
                conn = HTTPConnection(host, port, timeout=self.timeout)
                conn.request(method.upper(), path, body=body, headers=headers)
                resp = conn.getresponse()
                status = resp.status
                resp_body = resp.read()
                conn.close()
                if status >= 400:
                    raise APIError(f"HTTP {status}: {resp_body.decode(errors='ignore')}")
                if resp_body:
                    return json.loads(resp_body.decode())
                return {}
            except Exception as fallback_error:
                logger.error(f"Fallback HTTP failed: {fallback_error}")
                raise APIError(str(fallback_error))
    
    def get(self, endpoint: str, params: Dict = None) -> Dict[str, Any]:
        """Make GET request."""
        return self._request('GET', endpoint, params=params)
    
    def post(self, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        """Make POST request."""
        return self._request('POST', endpoint, data=data)
    
    def put(self, endpoint: str, data: Dict = None) -> Dict[str, Any]:
        """Make PUT request."""
        return self._request('PUT', endpoint, data=data)
    
    def delete(self, endpoint: str) -> Dict[str, Any]:
        """Make DELETE request."""
        return self._request('DELETE', endpoint)
    
    # Device API methods
    def register_device(self, device_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Register this device with the server using self-registration endpoint.
        
        Args:
            device_info: Device information
        
        Returns:
            Registration response with device ID and API key
        """
        return self.post('devices/register', device_info)
    
    def send_heartbeat(self, device_id: str, status: Dict = None) -> Dict[str, Any]:
        """
        Send heartbeat to server.
        
        Args:
            device_id: Device ID
            status: Optional status information
        
        Returns:
            Heartbeat response
        """
        return self.post(f'devices/{device_id}/heartbeat', status or {})
    
    def get_device_config(self, device_id: str) -> Dict[str, Any]:
        """
        Get device configuration from server.
        
        Args:
            device_id: Device ID
        
        Returns:
            Device configuration
        """
        return self.get(f'devices/{device_id}', params={'include_config': 'true'})
    
    # Policy API methods
    def get_policies(self, device_id: str = None) -> List[Dict[str, Any]]:
        """
        Get policies (optionally filtered for a device).
        
        Args:
            device_id: Optional device ID filter
        
        Returns:
            List of policies
        """
        params = {'device_id': device_id} if device_id else None
        response = self.get('policies', params=params)
        return response.get('policies', [])
    
    def get_policy(self, policy_id: str) -> Dict[str, Any]:
        """
        Get policy details.
        
        Args:
            policy_id: Policy ID
        
        Returns:
            Policy details
        """
        return self.get(f'policies/{policy_id}')
    
    def get_translated_policy(
        self,
        policy_id: str,
        os_type: str,
        output_format: str = 'config'
    ) -> Dict[str, Any]:
        """
        Get policy translated for specific OS.
        
        Args:
            policy_id: Policy ID
            os_type: Target OS type
            output_format: Output format
        
        Returns:
            Translated policy configuration
        """
        return self.post('policies/translate', {
            'policy_id': policy_id,
            'os_type': os_type,
            'format': output_format
        })
    
    # Tunnel API methods
    def get_tunnels(self, device_id: str = None) -> List[Dict[str, Any]]:
        """
        Get tunnels (optionally filtered for a device).
        
        Args:
            device_id: Optional device ID filter
        
        Returns:
            List of tunnels
        """
        params = {'device_id': device_id} if device_id else None
        response = self.get('tunnels', params=params)
        return response.get('tunnels', [])
    
    def update_tunnel_status(
        self,
        tunnel_id: str,
        status: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Update tunnel status.
        
        Args:
            tunnel_id: Tunnel ID
            status: Status information
        
        Returns:
            Update response
        """
        return self.post(f'tunnels/{tunnel_id}/stats', status)
    
    # Certificate API methods
    def get_ca_certificate(self) -> str:
        """
        Get CA certificate.
        
        Returns:
            CA certificate in PEM format
        """
        response = self.get('certificates/ca')
        return response.get('ca_certificate', '')
    
    def get_device_certificate(self, device_id: str) -> Dict[str, Any]:
        """
        Get certificate for device.
        
        Args:
            device_id: Device ID
        
        Returns:
            Certificate information
        """
        response = self.get('certificates', params={'device_id': device_id})
        certificates = response.get('certificates', [])
        return certificates[0] if certificates else None
    
    def request_certificate(
        self,
        common_name: str,
        device_id: str = None,
        san: List[str] = None
    ) -> Dict[str, Any]:
        """
        Request a new certificate.
        
        Args:
            common_name: Certificate common name
            device_id: Device ID
            san: Subject Alternative Names
        
        Returns:
            Certificate and private key
        """
        return self.post('certificates/generate', {
            'common_name': common_name,
            'device_id': device_id,
            'san': san or []
        })
    
    # Health check
    def health_check(self) -> bool:
        """
        Check server health.
        
        Returns:
            True if server is healthy
        """
        print("DEBUG: Entering health_check", flush=True)
        try:
            # Use a minimal raw HTTP GET to avoid requests/urllib3 stack crashes
            from http.client import HTTPConnection
            from urllib.parse import urlparse

            url = urljoin(self.server_url, '/health')
            if url.startswith('https://'):
                url = url.replace('https://', 'http://', 1)
            if 'localhost' in url:
                url = url.replace('localhost', '127.0.0.1')

            parsed = urlparse(url)
            host = parsed.hostname
            port = parsed.port or 80
            path = parsed.path or '/'
            conn = HTTPConnection(host, port, timeout=5)
            print(f"DEBUG: Raw health GET to {host}:{port}{path}", flush=True)
            conn.request('GET', path, headers={'Connection': 'close'})
            resp = conn.getresponse()
            status = resp.status
            resp.read()  # drain
            conn.close()
            print(f"DEBUG: Health check status: {status}", flush=True)
            return status == 200
        except Exception as e:
            print(f"DEBUG: Health check failed with exception: {e}", flush=True)
            import traceback
            traceback.print_exc()
            return False


class APIError(Exception):
    """Exception for API errors."""
    pass


def create_client_from_config(config) -> APIClient:
    """
    Create API client from agent configuration.
    
    Args:
        config: AgentConfig instance
    
    Returns:
        Configured APIClient
    """
    return APIClient(
        server_url=config.server_url,
        api_key=config.api_key,
        verify_ssl=config.get('server', 'verify_ssl', default=True),
        ca_cert=config.get('server', 'ca_cert'),
        timeout=config.get('server', 'timeout', default=30)
    )
