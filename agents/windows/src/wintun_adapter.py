"""
Wintun Virtual Network Adapter Manager

Manages virtual network adapters using Wintun for IPsec traffic on Windows.
"""

import os
import ctypes
import logging
import threading
from ctypes import wintypes, c_void_p, POINTER, c_wchar_p, c_ulong, Structure
from typing import Optional, Callable

logger = logging.getLogger(__name__)


# Define GUID structure
class GUID(Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8)
    ]


class WintunAdapter:
    """
    Wintun adapter wrapper for IPsec tunnels.
    
    Provides a virtual network interface for IPsec traffic routing.
    """
    
    # Wintun API constants
    WINTUN_MIN_RING_CAPACITY = 0x20000   # 128 KiB
    WINTUN_MAX_RING_CAPACITY = 0x4000000  # 64 MiB
    WINTUN_MAX_IP_PACKET_SIZE = 0xFFFF
    
    def __init__(self, wintun_dll_path: str = None):
        """
        Initialize Wintun adapter manager.
        
        Args:
            wintun_dll_path: Path to wintun.dll
        """
        self.wintun_dll_path = wintun_dll_path or os.path.join(
            os.path.dirname(__file__), '..', 'wintun.dll'
        )
        self._wintun = None
        self._adapter = None
        self._session = None
        self._read_event = None
        self._running = False
        self._read_thread = None
        self._packet_callback: Optional[Callable] = None
        
        # Load Wintun library
        self._load_wintun()
    
    def _load_wintun(self):
        """Load Wintun DLL and set up function signatures."""
        try:
            if not os.path.exists(self.wintun_dll_path):
                logger.error(f"Wintun DLL not found: {self.wintun_dll_path}")
                return
            
            self._wintun = ctypes.CDLL(self.wintun_dll_path)
            logger.info(f"Loaded Wintun from {self.wintun_dll_path}")
            
            # Define function signatures
            # WintunCreateAdapter
            self._wintun.WintunCreateAdapter.argtypes = [
                c_wchar_p,  # Name
                c_wchar_p,  # TunnelType
                POINTER(GUID)  # RequestedGUID
            ]
            self._wintun.WintunCreateAdapter.restype = c_void_p
            
            # WintunOpenAdapter
            self._wintun.WintunOpenAdapter.argtypes = [c_wchar_p]  # Name
            self._wintun.WintunOpenAdapter.restype = c_void_p
            
            # WintunCloseAdapter
            self._wintun.WintunCloseAdapter.argtypes = [c_void_p]  # Adapter
            self._wintun.WintunCloseAdapter.restype = None
            
            # WintunDeleteDriver
            self._wintun.WintunDeleteDriver.argtypes = []
            self._wintun.WintunDeleteDriver.restype = wintypes.BOOL
            
            # WintunGetAdapterLUID
            self._wintun.WintunGetAdapterLUID.argtypes = [
                c_void_p,  # Adapter
                POINTER(wintypes.LARGE_INTEGER)  # Luid
            ]
            self._wintun.WintunGetAdapterLUID.restype = None
            
            # WintunStartSession
            self._wintun.WintunStartSession.argtypes = [
                c_void_p,  # Adapter
                c_ulong    # Capacity
            ]
            self._wintun.WintunStartSession.restype = c_void_p
            
            # WintunEndSession
            self._wintun.WintunEndSession.argtypes = [c_void_p]  # Session
            self._wintun.WintunEndSession.restype = None
            
            # WintunGetReadWaitEvent
            self._wintun.WintunGetReadWaitEvent.argtypes = [c_void_p]  # Session
            self._wintun.WintunGetReadWaitEvent.restype = wintypes.HANDLE
            
            # WintunReceivePacket
            self._wintun.WintunReceivePacket.argtypes = [
                c_void_p,  # Session
                POINTER(wintypes.DWORD)  # PacketSize
            ]
            self._wintun.WintunReceivePacket.restype = POINTER(ctypes.c_ubyte)
            
            # WintunReleaseReceivePacket
            self._wintun.WintunReleaseReceivePacket.argtypes = [
                c_void_p,  # Session
                POINTER(ctypes.c_ubyte)  # Packet
            ]
            self._wintun.WintunReleaseReceivePacket.restype = None
            
            # WintunAllocateSendPacket
            self._wintun.WintunAllocateSendPacket.argtypes = [
                c_void_p,  # Session
                wintypes.DWORD  # PacketSize
            ]
            self._wintun.WintunAllocateSendPacket.restype = POINTER(ctypes.c_ubyte)
            
            # WintunSendPacket
            self._wintun.WintunSendPacket.argtypes = [
                c_void_p,  # Session
                POINTER(ctypes.c_ubyte)  # Packet
            ]
            self._wintun.WintunSendPacket.restype = None
            
            logger.debug("Wintun function signatures initialized")
            
        except Exception as e:
            logger.error(f"Failed to load Wintun: {e}")
            self._wintun = None
    
    def close_existing_adapter(self, name: str) -> bool:
        """
        Close any existing adapter with the given name.
        
        Args:
            name: Adapter name to close
            
        Returns:
            True if closed or didn't exist
        """
        if not self._wintun:
            return False
        
        try:
            logger.info(f"Checking for existing adapter: {name}")
            ctypes.set_last_error(0)
            existing = self._wintun.WintunOpenAdapter(name)
            
            if existing:
                logger.info(f"Found existing adapter, closing it...")
                self._wintun.WintunCloseAdapter(existing)
                logger.info(f"Closed existing adapter: {name}")
                return True
            else:
                logger.info(f"No existing adapter found: {name}")
                return True
        except Exception as e:
            logger.warning(f"Error checking for existing adapter: {e}")
            return True  # Continue anyway
    
    def create_adapter(self, name: str = "UnifiedIPsec", tunnel_type: str = "IPsec") -> bool:
        """
        Create or open a Wintun adapter.
        
        Args:
            name: Adapter name
            tunnel_type: Tunnel type identifier
        
        Returns:
            True if successful
        """
        if not self._wintun:
            logger.error("Wintun not loaded")
            return False
        
        try:
            # First, try to close any existing adapter to ensure clean state
            self.close_existing_adapter(name)
            
            # Now create a fresh adapter
            logger.info(f"Creating new adapter: {name}")
            ctypes.set_last_error(0)
            
            self._adapter = self._wintun.WintunCreateAdapter(
                name,
                tunnel_type,
                None  # Let Wintun generate GUID
            )
            
            if self._adapter:
                logger.info(f"Created new adapter: {name} (handle: {self._adapter})")
            else:
                error = ctypes.get_last_error()
                if error != 0:
                    logger.info(f"Adapter does not exist (error {error}), will create new one")
                
                # Create new adapter
                logger.info(f"Creating new adapter: {name}")
                
                # Set GetLastError to 0 to distinguish errors
                ctypes.set_last_error(0)
                
                self._adapter = self._wintun.WintunCreateAdapter(
                    name,
                    tunnel_type,
                    None  # Let Wintun generate GUID
                )
                
                if not self._adapter:
                    error = ctypes.get_last_error()
                    if error == 0:
                        logger.error("Failed to create adapter: returned NULL but no error code set")
                        logger.error("Possible causes: insufficient privileges, Wintun driver not installed, or memory allocation failure")
                    elif error == 5:  # ERROR_ACCESS_DENIED
                        logger.error(f"Failed to create adapter: Access Denied (error {error})")
                        logger.error("You must run this program as Administrator to create network adapters")
                    else:
                        error_msg = ctypes.FormatError(error) if hasattr(ctypes, 'FormatError') else f"error code {error}"
                        logger.error(f"Failed to create adapter: {error_msg} (0x{error:x})")
                    return False
                
                logger.info(f"Created new adapter: {name} (handle: {self._adapter})")
            
            logger.info(f"Adapter ready: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create adapter: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def close_adapter(self):
        """Close the Wintun adapter."""
        if self._session:
            self.stop_session()
        
        if self._adapter and self._wintun:
            try:
                self._wintun.WintunCloseAdapter(self._adapter)
                logger.info("Adapter closed")
            except Exception as e:
                logger.error(f"Error closing adapter: {e}")
            finally:
                self._adapter = None
    
    def get_adapter_luid(self) -> Optional[int]:
        """
        Get the adapter's LUID (Locally Unique Identifier).
        
        Returns:
            Adapter LUID as integer
        """
        if not self._adapter or not self._wintun:
            return None
        
        try:
            luid = wintypes.LARGE_INTEGER()
            self._wintun.WintunGetAdapterLUID(self._adapter, ctypes.byref(luid))
            return luid.value
        except Exception as e:
            logger.error(f"Failed to get adapter LUID: {e}")
            return None
    
    def start_session(self, capacity: int = None) -> bool:
        """
        Start a Wintun session for packet I/O.
        
        Args:
            capacity: Ring buffer capacity (defaults to 2 MiB)
        
        Returns:
            True if successful
        """
        if not self._adapter or not self._wintun:
            logger.error("Adapter not initialized")
            return False
        
        if self._session:
            logger.warning("Session already started")
            return True
        
        try:
            capacity = capacity or 0x200000  # 2 MiB default
            
            logger.info(f"Starting Wintun session with capacity {capacity} bytes...")
            logger.info(f"Adapter handle: {self._adapter}")
            
            # Clear any previous error
            ctypes.set_last_error(0)
            
            self._session = self._wintun.WintunStartSession(self._adapter, capacity)
            
            error = ctypes.get_last_error()
            
            if not self._session:
                if error == 0:
                    logger.error("Failed to start session: returned NULL but no error code set")
                    logger.error("This might indicate the adapter handle is invalid or the DLL couldn't allocate memory")
                else:
                    error_msg = ctypes.FormatError(error) if hasattr(ctypes, 'FormatError') else f"error code {error}"
                    logger.error(f"Failed to start session: {error_msg} (0x{error:x})")
                return False
            
            logger.info(f"Session handle: {self._session}")
            
            # Get read event handle
            self._read_event = self._wintun.WintunGetReadWaitEvent(self._session)
            
            logger.info("Wintun session started")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start session: {e}")
            return False
    
    def stop_session(self):
        """Stop the Wintun session."""
        self._running = False
        
        # Wait for read thread to finish
        if self._read_thread and self._read_thread.is_alive():
            self._read_thread.join(timeout=2)
        
        if self._session and self._wintun:
            try:
                self._wintun.WintunEndSession(self._session)
                logger.info("Wintun session stopped")
            except Exception as e:
                logger.error(f"Error stopping session: {e}")
            finally:
                self._session = None
                self._read_event = None
    
    def set_packet_callback(self, callback: Callable[[bytes], None]):
        """
        Set callback for received packets.
        
        Args:
            callback: Function to call with received packet data
        """
        self._packet_callback = callback
    
    def start_reading(self):
        """Start reading packets from the adapter."""
        if not self._session:
            logger.error("Session not started")
            return False
        
        if self._running:
            logger.warning("Already reading packets")
            return True
        
        self._running = True
        self._read_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._read_thread.start()
        logger.info("Started packet reading")
        return True
    
    def _read_loop(self):
        """Read packets from Wintun in a loop."""
        kernel32 = ctypes.windll.kernel32
        
        while self._running:
            try:
                # Wait for packets (timeout 100ms)
                result = kernel32.WaitForSingleObject(self._read_event, 100)
                
                if result != 0:  # WAIT_OBJECT_0
                    continue
                
                # Read all available packets
                while self._running:
                    packet_size = wintypes.DWORD()
                    packet = self._wintun.WintunReceivePacket(
                        self._session,
                        ctypes.byref(packet_size)
                    )
                    
                    if not packet:
                        break
                    
                    try:
                        # Copy packet data
                        packet_data = bytes(packet[:packet_size.value])
                        
                        # Call callback if set
                        if self._packet_callback:
                            self._packet_callback(packet_data)
                    
                    finally:
                        # Always release packet
                        self._wintun.WintunReleaseReceivePacket(self._session, packet)
            
            except Exception as e:
                logger.error(f"Error reading packet: {e}")
                if not self._running:
                    break
    
    def send_packet(self, packet_data: bytes) -> bool:
        """
        Send a packet through the adapter.
        
        Args:
            packet_data: Raw packet bytes
        
        Returns:
            True if successful
        """
        if not self._session or not self._wintun:
            logger.error("Session not active")
            return False
        
        try:
            packet_size = len(packet_data)
            if packet_size > self.WINTUN_MAX_IP_PACKET_SIZE:
                logger.error(f"Packet too large: {packet_size}")
                return False
            
            # Allocate send packet
            packet = self._wintun.WintunAllocateSendPacket(self._session, packet_size)
            
            if not packet:
                logger.debug("Failed to allocate send packet (ring full?)")
                return False
            
            try:
                # Copy data to packet buffer
                ctypes.memmove(packet, packet_data, packet_size)
                
                # Send packet
                self._wintun.WintunSendPacket(self._session, packet)
                return True
            
            except Exception as e:
                logger.error(f"Error sending packet: {e}")
                return False
        
        except Exception as e:
            logger.error(f"Failed to send packet: {e}")
            return False
    
    def is_ready(self) -> bool:
        """Check if adapter and session are ready."""
        return self._adapter is not None and self._session is not None
    
    def __del__(self):
        """Cleanup on destruction."""
        self.close_adapter()
