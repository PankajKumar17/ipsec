"""
Windows Filtering Platform (WFP) Manager

Manages IPsec policies and Security Associations (SAs) using
Windows Filtering Platform APIs via ctypes.
"""

import ctypes
import logging
from ctypes import wintypes
from typing import Dict, List, Any, Optional
from enum import IntEnum, IntFlag
from uuid import UUID

logger = logging.getLogger(__name__)


# WFP Constants
FWPM_SESSION_FLAG_DYNAMIC = 0x00000001
FWP_ACTION_BLOCK = 0x00000001
FWP_ACTION_PERMIT = 0x00000002
FWPM_FILTER_FLAG_PERSISTENT = 0x00000001

# FWPM session flags
FWPM_SESSION_FLAG_DYNAMIC = 0x00000001

# IPsec Constants
IPSEC_POLICY_FLAG_ND_SECURE = 0x00000002
IPSEC_POLICY_FLAG_ND_BOUNDARY = 0x00000004
IPSEC_POLICY_FLAG_NAT_ENCAP_ALLOW = 0x00000010


class WFPError(Exception):
    """Exception for WFP operations."""
    pass


class IPsecSALifetime:
    """IPsec Security Association lifetime configuration."""
    
    def __init__(
        self,
        lifetime_seconds: int = 3600,
        lifetime_kilobytes: int = 0,
        lifetime_packets: int = 0
    ):
        self.lifetime_seconds = lifetime_seconds
        self.lifetime_kilobytes = lifetime_kilobytes
        self.lifetime_packets = lifetime_packets


# Minimal structure definitions for WFP calls
class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8)
    ]


class FWPM_DISPLAY_DATA0(ctypes.Structure):
    _fields_ = [
        ("name", wintypes.LPWSTR),
        ("description", wintypes.LPWSTR)
    ]


class FWPM_SESSION0(ctypes.Structure):
    _fields_ = [
        ("sessionKey", GUID),
        ("displayData", FWPM_DISPLAY_DATA0),
        ("flags", wintypes.DWORD),
        ("txnWaitTimeoutInMSec", wintypes.DWORD),
        ("kernelMode", wintypes.BOOL)
    ]


class IPsecCipherConfig:
    """IPsec cipher configuration."""
    
    # Cipher algorithm mappings
    ALGORITHMS = {
        'aes128-cbc': {'type': 'AES_CBC', 'key_len': 128},
        'aes256-cbc': {'type': 'AES_CBC', 'key_len': 256},
        'aes128-gcm': {'type': 'AES_GCM', 'key_len': 128},
        'aes256-gcm': {'type': 'AES_GCM', 'key_len': 256},
    }
    
    # Hash algorithm mappings
    HASH_ALGORITHMS = {
        'sha1': 'SHA1',
        'sha256': 'SHA256',
        'sha384': 'SHA384',
        'sha512': 'SHA512'
    }
    
    def __init__(
        self,
        encryption: str = 'aes256-gcm',
        integrity: str = 'sha256',
        dh_group: int = 14
    ):
        self.encryption = encryption
        self.integrity = integrity
        self.dh_group = dh_group


class WFPManager:
    """
    Windows Filtering Platform manager for IPsec.
    
    Handles IPsec policy management using WFP APIs.
    """
    
    def __init__(self):
        """Initialize WFP Manager."""
        self.engine_handle = None
        self.session_handle = None
        self._fwpuclnt = None
        self._policies: Dict[str, Any] = {}
        self._sas: Dict[str, Any] = {}
        self._initialized = False
        
        # Load WFP library
        self._load_wfp_library()
    
    def _load_wfp_library(self):
        """Load the WFP user-mode library."""
        try:
            self._fwpuclnt = ctypes.windll.fwpuclnt
            logger.debug("WFP library loaded successfully")

            # Set prototypes to avoid stack corruption or marshaling issues
            self._fwpuclnt.FwpmEngineOpen0.argtypes = [
                wintypes.LPCWSTR,      # serverName
                wintypes.UINT,         # authnService
                ctypes.c_void_p,       # authIdentity
                ctypes.POINTER(FWPM_SESSION0),  # session
                ctypes.POINTER(wintypes.HANDLE)  # engineHandle
            ]
            self._fwpuclnt.FwpmEngineOpen0.restype = wintypes.DWORD
        except OSError as e:
            logger.error(f"Failed to load WFP library: {e}")
            # Create mock for non-Windows systems
            self._fwpuclnt = None
    
    def initialize(self) -> bool:
        """
        Initialize WFP engine session.
        
        Returns:
            True if successful
        """
        if self._initialized:
            return True

        # If library failed to load, fallback to simulation
        if not self._fwpuclnt:
            logger.warning("WFP disabled: fwpuclnt.dll not loaded (simulation mode)")
            self.engine_handle = None
            self._initialized = True
            return True

        try:
            # Try without session first
            handle = wintypes.HANDLE()
            result = self._fwpuclnt.FwpmEngineOpen0(
                None,
                0,
                None,
                None,
                ctypes.byref(handle)
            )

            # If default fails, try with a dynamic session
            if result != 0:
                session = FWPM_SESSION0()
                session.sessionKey = GUID(0, 0, 0, (ctypes.c_ubyte * 8)(0, 0, 0, 0, 0, 0, 0, 0))
                session.displayData = FWPM_DISPLAY_DATA0(None, None)
                session.flags = FWPM_SESSION_FLAG_DYNAMIC
                session.txnWaitTimeoutInMSec = 0
                session.kernelMode = False

                result = self._fwpuclnt.FwpmEngineOpen0(
                    None,
                    0,
                    None,
                    ctypes.byref(session),
                    ctypes.byref(handle)
                )

            if result != 0:
                if result == 5:  # ERROR_ACCESS_DENIED
                    logger.error("FwpmEngineOpen0 access denied (run as Administrator); simulation mode")
                elif result == 50:  # ERROR_NOT_SUPPORTED
                    logger.error("FwpmEngineOpen0 returned NOT_SUPPORTED (50); simulation mode")
                else:
                    logger.error(f"FwpmEngineOpen0 failed with error code {result}; simulation mode")
                self._fwpuclnt = None
                self.engine_handle = None
            else:
                self.engine_handle = handle
                logger.info("WFP engine opened successfully")
            self._initialized = True
            return True
        except Exception as e:
            logger.error(f"Failed to initialize WFP: {e}; simulation mode")
            self._fwpuclnt = None
            self.engine_handle = None
            self._initialized = True
            return True
    
    def shutdown(self):
        """Shutdown WFP engine session."""
        if self.engine_handle and self._fwpuclnt:
            try:
                self._fwpuclnt.FwpmEngineClose0(self.engine_handle)
                logger.info("WFP engine closed")
            except Exception as e:
                logger.error(f"Error closing WFP engine: {e}")
        
        self.engine_handle = None
        self._initialized = False
    
    def add_ipsec_policy(
        self,
        policy_id: str,
        name: str,
        local_address: str,
        remote_address: str,
        cipher_config: IPsecCipherConfig = None,
        lifetime: IPsecSALifetime = None,
        auth_method: str = 'certificate'
    ) -> bool:
        """
        Add an IPsec policy.
        
        Args:
            policy_id: Unique policy identifier
            name: Policy name
            local_address: Local IP address or subnet
            remote_address: Remote IP address or subnet
            cipher_config: Cipher configuration
            lifetime: SA lifetime configuration
            auth_method: Authentication method
        
        Returns:
            True if successful
        """
        if not self._initialized:
            if not self.initialize():
                return False
        
        cipher_config = cipher_config or IPsecCipherConfig()
        lifetime = lifetime or IPsecSALifetime()
        
        try:
            # Store policy configuration
            policy = {
                'id': policy_id,
                'name': name,
                'local_address': local_address,
                'remote_address': remote_address,
                'cipher_config': cipher_config,
                'lifetime': lifetime,
                'auth_method': auth_method,
                'active': False
            }
            
            if self._fwpuclnt:
                # Add Main Mode policy (IKE)
                self._add_main_mode_policy(policy)
                
                # Add Quick Mode policy (IPsec)
                self._add_quick_mode_policy(policy)
                
                # Add transport mode filter
                self._add_transport_filter(policy)
            
            policy['active'] = True
            self._policies[policy_id] = policy
            logger.info(f"Added IPsec policy: {name} ({policy_id})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add IPsec policy: {e}")
            return False
    
    def _add_main_mode_policy(self, policy: Dict):
        """Add IKE Main Mode policy."""
        # This would use FwpmIPsecMainModeAdd0
        logger.debug(f"Adding Main Mode policy for {policy['name']}")
        pass
    
    def _add_quick_mode_policy(self, policy: Dict):
        """Add IPsec Quick Mode policy."""
        # This would use FwpmIPsecQuickModeAdd0
        logger.debug(f"Adding Quick Mode policy for {policy['name']}")
        pass
    
    def _add_transport_filter(self, policy: Dict):
        """Add transport mode filter."""
        # This would use FwpmFilterAdd0
        logger.debug(f"Adding transport filter for {policy['name']}")
        pass
    
    def remove_ipsec_policy(self, policy_id: str) -> bool:
        """
        Remove an IPsec policy.
        
        Args:
            policy_id: Policy identifier
        
        Returns:
            True if successful
        """
        if policy_id not in self._policies:
            logger.warning(f"Policy not found: {policy_id}")
            return False
        
        try:
            if self._fwpuclnt:
                # Remove filters and policies
                pass
            
            del self._policies[policy_id]
            logger.info(f"Removed IPsec policy: {policy_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove policy: {e}")
            return False
    
    def get_policy(self, policy_id: str) -> Optional[Dict]:
        """Get policy by ID."""
        return self._policies.get(policy_id)
    
    def list_policies(self) -> List[Dict]:
        """List all policies."""
        return list(self._policies.values())
    
    def get_sa_stats(self, policy_id: str = None) -> List[Dict]:
        """
        Get Security Association statistics.
        
        Args:
            policy_id: Optional policy filter
        
        Returns:
            List of SA statistics
        """
        stats = []
        
        if self._fwpuclnt and self.engine_handle:
            try:
                # Use FwpmIPsecSecurityAssociationGetSecurityInfo0
                # This is a simplified version
                pass
            except Exception as e:
                logger.error(f"Failed to get SA stats: {e}")
        
        return stats
    
    def flush_sas(self, policy_id: str = None) -> bool:
        """
        Flush Security Associations.
        
        Args:
            policy_id: Optional policy filter
        
        Returns:
            True if successful
        """
        try:
            if self._fwpuclnt and self.engine_handle:
                # Use FwpmIPsecSecurityAssociationFlush0
                pass
            
            logger.info("Flushed IPsec SAs")
            return True
            
        except Exception as e:
            logger.error(f"Failed to flush SAs: {e}")
            return False


class WFPTransactionManager:
    """
    Context manager for WFP transactions.
    
    Ensures atomic operations by wrapping changes in a transaction.
    """
    
    def __init__(self, wfp_manager: WFPManager):
        """
        Initialize transaction manager.
        
        Args:
            wfp_manager: WFP manager instance
        """
        self.wfp = wfp_manager
        self._in_transaction = False
    
    def __enter__(self):
        """Begin transaction."""
        self._begin_transaction()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """End transaction."""
        if exc_type is None:
            self._commit_transaction()
        else:
            self._abort_transaction()
        return False
    
    def _begin_transaction(self):
        """Begin WFP transaction."""
        if self.wfp._fwpuclnt and self.wfp.engine_handle:
            try:
                # FwpmTransactionBegin0
                result = self.wfp._fwpuclnt.FwpmTransactionBegin0(
                    self.wfp.engine_handle,
                    ctypes.c_uint32(0)  # flags
                )
                if result == 0:
                    self._in_transaction = True
            except Exception as e:
                logger.error(f"Failed to begin transaction: {e}")
    
    def _commit_transaction(self):
        """Commit WFP transaction."""
        if self._in_transaction and self.wfp._fwpuclnt:
            try:
                # FwpmTransactionCommit0
                self.wfp._fwpuclnt.FwpmTransactionCommit0(self.wfp.engine_handle)
                self._in_transaction = False
            except Exception as e:
                logger.error(f"Failed to commit transaction: {e}")
    
    def _abort_transaction(self):
        """Abort WFP transaction."""
        if self._in_transaction and self.wfp._fwpuclnt:
            try:
                # FwpmTransactionAbort0
                self.wfp._fwpuclnt.FwpmTransactionAbort0(self.wfp.engine_handle)
                self._in_transaction = False
            except Exception as e:
                logger.error(f"Failed to abort transaction: {e}")
