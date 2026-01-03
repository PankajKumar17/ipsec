"""
VICI Client Module

Python client for StrongSwan's VICI (Versatile IKE Control Interface).
"""

import socket
import struct
import logging
from typing import Dict, List, Any, Optional, Generator
from enum import IntEnum

logger = logging.getLogger(__name__)


class VICIMessageType(IntEnum):
    """VICI message types."""
    CMD_REQUEST = 0
    CMD_RESPONSE = 1
    CMD_UNKNOWN = 2
    EVENT_REGISTER = 3
    EVENT_UNREGISTER = 4
    EVENT_CONFIRM = 5
    EVENT = 6


class VICIElementType(IntEnum):
    """VICI element types."""
    SECTION_START = 1
    SECTION_END = 2
    KEY_VALUE = 3
    LIST_START = 4
    LIST_ITEM = 5
    LIST_END = 6


class VICIError(Exception):
    """VICI protocol error."""
    pass


class VICIClient:
    """
    VICI (Versatile IKE Control Interface) client.
    
    Communicates with StrongSwan daemon via VICI protocol.
    """
    
    DEFAULT_SOCKET = '/var/run/charon.vici'
    
    def __init__(self, socket_path: str = None):
        """
        Initialize VICI client.
        
        Args:
            socket_path: Path to VICI socket
        """
        self.socket_path = socket_path or self.DEFAULT_SOCKET
        self._socket: Optional[socket.socket] = None
        self._connected = False
    
    def connect(self) -> bool:
        """
        Connect to VICI socket.
        
        Returns:
            True if connected
        """
        try:
            self._socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._socket.connect(self.socket_path)
            self._connected = True
            logger.debug(f"Connected to VICI socket: {self.socket_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to VICI: {e}")
            self._connected = False
            return False
    
    def disconnect(self):
        """Disconnect from VICI socket."""
        if self._socket:
            try:
                self._socket.close()
            except Exception:
                pass
            self._socket = None
        self._connected = False
    
    def _ensure_connected(self):
        """Ensure connection is established."""
        if not self._connected:
            if not self.connect():
                raise VICIError("Not connected to VICI")
    
    def _send_message(self, msg_type: VICIMessageType, name: str = None, message: Dict = None):
        """
        Send a VICI message.
        
        Args:
            msg_type: Message type
            name: Command/event name
            message: Message content
        """
        self._ensure_connected()
        
        # Encode message
        data = self._encode_message(name, message)
        
        # Build packet
        packet = struct.pack('!BI', msg_type, len(data)) + data
        
        self._socket.sendall(packet)
    
    def _receive_message(self) -> tuple:
        """
        Receive a VICI message.
        
        Returns:
            Tuple of (message_type, name, message_dict)
        """
        self._ensure_connected()
        
        # Read header
        header = self._recv_exact(5)
        msg_type, length = struct.unpack('!BI', header)
        
        # Read payload
        data = self._recv_exact(length) if length > 0 else b''
        
        # Decode message
        name, message = self._decode_message(data)
        
        return VICIMessageType(msg_type), name, message
    
    def _recv_exact(self, length: int) -> bytes:
        """Receive exact number of bytes."""
        data = b''
        while len(data) < length:
            chunk = self._socket.recv(length - len(data))
            if not chunk:
                raise VICIError("Connection closed")
            data += chunk
        return data
    
    def _encode_message(self, name: str = None, message: Dict = None) -> bytes:
        """
        Encode VICI message.
        
        Args:
            name: Command name
            message: Message dictionary
        
        Returns:
            Encoded bytes
        """
        data = b''
        
        # Encode name
        if name:
            name_bytes = name.encode('utf-8')
            data += struct.pack('!B', len(name_bytes)) + name_bytes
        
        # Encode message
        if message:
            data += self._encode_dict(message)
        
        return data
    
    def _encode_dict(self, d: Dict) -> bytes:
        """Encode dictionary to VICI format."""
        data = b''
        
        for key, value in d.items():
            key_bytes = key.encode('utf-8')
            
            if isinstance(value, dict):
                # Section
                data += struct.pack('!B', VICIElementType.SECTION_START)
                data += struct.pack('!B', len(key_bytes)) + key_bytes
                data += self._encode_dict(value)
                data += struct.pack('!B', VICIElementType.SECTION_END)
                
            elif isinstance(value, list):
                # List
                data += struct.pack('!B', VICIElementType.LIST_START)
                data += struct.pack('!B', len(key_bytes)) + key_bytes
                for item in value:
                    item_bytes = str(item).encode('utf-8')
                    data += struct.pack('!B', VICIElementType.LIST_ITEM)
                    data += struct.pack('!H', len(item_bytes)) + item_bytes
                data += struct.pack('!B', VICIElementType.LIST_END)
                
            else:
                # Key-value
                data += struct.pack('!B', VICIElementType.KEY_VALUE)
                data += struct.pack('!B', len(key_bytes)) + key_bytes
                value_bytes = str(value).encode('utf-8')
                data += struct.pack('!H', len(value_bytes)) + value_bytes
        
        return data
    
    def _decode_message(self, data: bytes) -> tuple:
        """
        Decode VICI message.
        
        Args:
            data: Raw message bytes
        
        Returns:
            Tuple of (name, message_dict)
        """
        if not data:
            return None, {}
        
        offset = 0
        
        # Decode name
        name_len = data[offset]
        offset += 1
        name = data[offset:offset + name_len].decode('utf-8') if name_len > 0 else None
        offset += name_len
        
        # Decode message
        message, _ = self._decode_dict(data, offset)
        
        return name, message
    
    def _decode_dict(self, data: bytes, offset: int) -> tuple:
        """Decode dictionary from VICI format."""
        result = {}
        
        while offset < len(data):
            elem_type = data[offset]
            offset += 1
            
            if elem_type == VICIElementType.SECTION_START:
                key_len = data[offset]
                offset += 1
                key = data[offset:offset + key_len].decode('utf-8')
                offset += key_len
                result[key], offset = self._decode_dict(data, offset)
                
            elif elem_type == VICIElementType.SECTION_END:
                break
                
            elif elem_type == VICIElementType.KEY_VALUE:
                key_len = data[offset]
                offset += 1
                key = data[offset:offset + key_len].decode('utf-8')
                offset += key_len
                value_len = struct.unpack('!H', data[offset:offset + 2])[0]
                offset += 2
                result[key] = data[offset:offset + value_len].decode('utf-8')
                offset += value_len
                
            elif elem_type == VICIElementType.LIST_START:
                key_len = data[offset]
                offset += 1
                key = data[offset:offset + key_len].decode('utf-8')
                offset += key_len
                result[key] = []
                
            elif elem_type == VICIElementType.LIST_ITEM:
                item_len = struct.unpack('!H', data[offset:offset + 2])[0]
                offset += 2
                # Find the current list being built
                for k, v in reversed(list(result.items())):
                    if isinstance(v, list):
                        v.append(data[offset:offset + item_len].decode('utf-8'))
                        break
                offset += item_len
                
            elif elem_type == VICIElementType.LIST_END:
                pass
            
            else:
                break
        
        return result, offset
    
    def request(self, command: str, message: Dict = None) -> Dict:
        """
        Send command and receive response.
        
        Args:
            command: Command name
            message: Command parameters
        
        Returns:
            Response dictionary
        """
        self._send_message(VICIMessageType.CMD_REQUEST, command, message)
        
        msg_type, name, response = self._receive_message()
        
        if msg_type == VICIMessageType.CMD_UNKNOWN:
            raise VICIError(f"Unknown command: {command}")
        
        if msg_type != VICIMessageType.CMD_RESPONSE:
            raise VICIError(f"Unexpected response type: {msg_type}")
        
        return response
    
    def stream(self, command: str, message: Dict = None) -> Generator[Dict, None, None]:
        """
        Stream command results.
        
        Args:
            command: Command name
            message: Command parameters
        
        Yields:
            Response dictionaries
        """
        self._send_message(VICIMessageType.CMD_REQUEST, command, message)
        
        while True:
            msg_type, name, response = self._receive_message()
            
            if msg_type == VICIMessageType.CMD_RESPONSE:
                # End of stream
                if response:
                    yield response
                break
            elif msg_type == VICIMessageType.CMD_UNKNOWN:
                raise VICIError(f"Unknown command: {command}")
            else:
                yield response
    
    # High-level API methods
    
    def version(self) -> Dict:
        """Get StrongSwan version information."""
        return self.request('version')
    
    def stats(self) -> Dict:
        """Get daemon statistics."""
        return self.request('stats')
    
    def list_sas(self) -> List[Dict]:
        """List all Security Associations."""
        return list(self.stream('list-sas'))
    
    def list_conns(self) -> List[Dict]:
        """List all configured connections."""
        return list(self.stream('list-conns'))
    
    def list_certs(self) -> List[Dict]:
        """List all loaded certificates."""
        return list(self.stream('list-certs'))
    
    def list_authorities(self) -> List[Dict]:
        """List certificate authorities."""
        return list(self.stream('list-authorities'))
    
    def list_policies(self) -> List[Dict]:
        """List installed policies."""
        return list(self.stream('list-policies'))
    
    def get_conns(self) -> List[Dict]:
        """Get all connection configurations."""
        return list(self.stream('get-conns'))
    
    def load_conn(self, name: str, config: Dict) -> Dict:
        """
        Load a connection configuration.
        
        Args:
            name: Connection name
            config: Connection configuration
        
        Returns:
            Response dictionary
        """
        return self.request('load-conn', {name: config})
    
    def unload_conn(self, name: str) -> Dict:
        """
        Unload a connection configuration.
        
        Args:
            name: Connection name
        
        Returns:
            Response dictionary
        """
        return self.request('unload-conn', {'name': name})
    
    def initiate(self, child: str, ike: str = None, timeout: int = 0) -> Dict:
        """
        Initiate a connection.
        
        Args:
            child: Child SA name
            ike: IKE SA name (optional)
            timeout: Timeout in seconds
        
        Returns:
            Response dictionary
        """
        msg = {'child': child}
        if ike:
            msg['ike'] = ike
        if timeout:
            msg['timeout'] = str(timeout)
        return self.request('initiate', msg)
    
    def terminate(self, child: str = None, ike: str = None, child_id: int = None, ike_id: int = None) -> Dict:
        """
        Terminate a connection.
        
        Args:
            child: Child SA name
            ike: IKE SA name
            child_id: Child SA unique ID
            ike_id: IKE SA unique ID
        
        Returns:
            Response dictionary
        """
        msg = {}
        if child:
            msg['child'] = child
        if ike:
            msg['ike'] = ike
        if child_id:
            msg['child-id'] = str(child_id)
        if ike_id:
            msg['ike-id'] = str(ike_id)
        return self.request('terminate', msg)
    
    def rekey(self, child: str = None, ike: str = None, child_id: int = None, ike_id: int = None) -> Dict:
        """
        Rekey a connection.
        
        Args:
            child: Child SA name
            ike: IKE SA name
            child_id: Child SA unique ID
            ike_id: IKE SA unique ID
        
        Returns:
            Response dictionary
        """
        msg = {}
        if child:
            msg['child'] = child
        if ike:
            msg['ike'] = ike
        if child_id:
            msg['child-id'] = str(child_id)
        if ike_id:
            msg['ike-id'] = str(ike_id)
        return self.request('rekey', msg)
    
    def load_cert(self, cert_type: str, cert_data: str) -> Dict:
        """
        Load a certificate.
        
        Args:
            cert_type: Certificate type (X509, X509_AC, X509_CRL)
            cert_data: Base64-encoded certificate
        
        Returns:
            Response dictionary
        """
        return self.request('load-cert', {
            'type': cert_type,
            'data': cert_data
        })
    
    def load_key(self, key_type: str, key_data: str) -> Dict:
        """
        Load a private key.
        
        Args:
            key_type: Key type (RSA, ECDSA, etc.)
            key_data: Base64-encoded private key
        
        Returns:
            Response dictionary
        """
        return self.request('load-key', {
            'type': key_type,
            'data': key_data
        })
    
    def unload_key(self, key_id: str) -> Dict:
        """
        Unload a private key.
        
        Args:
            key_id: Key identifier
        
        Returns:
            Response dictionary
        """
        return self.request('unload-key', {'id': key_id})
    
    def load_shared(self, shared_type: str, data: str, owners: List[str] = None) -> Dict:
        """
        Load a shared secret.
        
        Args:
            shared_type: Secret type (IKE, PPTP, etc.)
            data: Base64-encoded secret
            owners: List of owner identifiers
        
        Returns:
            Response dictionary
        """
        msg = {
            'type': shared_type,
            'data': data
        }
        if owners:
            msg['owners'] = owners
        return self.request('load-shared', msg)
    
    def clear_creds(self) -> Dict:
        """Clear all loaded credentials."""
        return self.request('clear-creds')
    
    def flush_certs(self, cert_type: str = None) -> Dict:
        """
        Flush cached certificates.
        
        Args:
            cert_type: Certificate type to flush (optional)
        
        Returns:
            Response dictionary
        """
        msg = {}
        if cert_type:
            msg['type'] = cert_type
        return self.request('flush-certs', msg)
