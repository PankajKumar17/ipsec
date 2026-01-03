"""
Basic Wintun functionality test
Tests adapter creation and session start in isolation
"""

import os
import sys
import ctypes
from ctypes import wintypes, c_void_p, c_wchar_p, c_ulong, Structure, POINTER

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

# Define GUID structure
class GUID(Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", wintypes.BYTE * 8)
    ]

def test_wintun_basic():
    """Test basic Wintun functionality."""
    
    print("=" * 70)
    print("Wintun Basic Functionality Test")
    print("=" * 70)
    
    # Check if running as admin
    try:
        is_admin = ctypes.windll.shell32.IsUserAnAdmin()
        print(f"\n✓ Running as Administrator: {bool(is_admin)}")
        if not is_admin:
            print("  ⚠ WARNING: You must run as Administrator to create adapters!")
            return 1
    except:
        print("\n⚠ Could not check admin status")
    
    # Wintun DLL path
    dll_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))
    print(f"\n[1/5] Checking Wintun DLL...")
    print(f"  Path: {dll_path}")
    
    if not os.path.exists(dll_path):
        print(f"  ✗ ERROR: Wintun DLL not found!")
        return 1
    
    print(f"  ✓ DLL exists (size: {os.path.getsize(dll_path)} bytes)")
    
    # Load DLL
    print(f"\n[2/5] Loading Wintun DLL...")
    try:
        wintun = ctypes.CDLL(dll_path)
        print(f"  ✓ DLL loaded successfully")
    except Exception as e:
        print(f"  ✗ ERROR: Failed to load DLL: {e}")
        return 1
    
    # Set up function signatures
    print(f"\n[3/5] Setting up function signatures...")
    try:
        wintun.WintunCreateAdapter.argtypes = [c_wchar_p, c_wchar_p, POINTER(GUID)]
        wintun.WintunCreateAdapter.restype = c_void_p
        
        wintun.WintunOpenAdapter.argtypes = [c_wchar_p]
        wintun.WintunOpenAdapter.restype = c_void_p
        
        wintun.WintunCloseAdapter.argtypes = [c_void_p]
        wintun.WintunCloseAdapter.restype = None
        
        wintun.WintunStartSession.argtypes = [c_void_p, c_ulong]
        wintun.WintunStartSession.restype = c_void_p
        
        wintun.WintunEndSession.argtypes = [c_void_p]
        wintun.WintunEndSession.restype = None
        
        print(f"  ✓ Function signatures configured")
    except Exception as e:
        print(f"  ✗ ERROR: Failed to set up functions: {e}")
        return 1
    
    # Try to create adapter
    print(f"\n[4/5] Creating Wintun adapter...")
    adapter_name = "TestWintun"
    
    ctypes.set_last_error(0)
    adapter = wintun.WintunCreateAdapter(adapter_name, "IPsec", None)
    error = ctypes.get_last_error()
    
    if not adapter:
        print(f"  ✗ ERROR: Failed to create adapter")
        print(f"    Error code: {error} (0x{error:x})")
        if error == 5:
            print(f"    Access Denied - You must run as Administrator!")
        elif error == 183:
            print(f"    Adapter already exists, trying to open...")
            ctypes.set_last_error(0)
            adapter = wintun.WintunOpenAdapter(adapter_name)
            error = ctypes.get_last_error()
            if not adapter:
                print(f"    ✗ ERROR: Failed to open existing adapter (error {error})")
                return 1
            print(f"    ✓ Opened existing adapter (handle: {adapter})")
        else:
            return 1
    else:
        print(f"  ✓ Adapter created successfully (handle: {adapter})")
    
    # Try to start session
    print(f"\n[5/5] Starting Wintun session...")
    capacity = 0x200000  # 2 MiB
    
    ctypes.set_last_error(0)
    session = wintun.WintunStartSession(adapter, capacity)
    error = ctypes.get_last_error()
    
    if not session:
        print(f"  ✗ ERROR: Failed to start session")
        print(f"    Error code: {error} (0x{error:x})")
        print(f"    Adapter handle was: {adapter}")
        print(f"    Capacity was: {capacity} (0x{capacity:x})")
        
        # Clean up
        wintun.WintunCloseAdapter(adapter)
        return 1
    
    print(f"  ✓ Session started successfully (handle: {session})")
    
    # Clean up
    print(f"\nCleaning up...")
    wintun.WintunEndSession(session)
    print(f"  ✓ Session ended")
    
    wintun.WintunCloseAdapter(adapter)
    print(f"  ✓ Adapter closed")
    
    print("\n" + "=" * 70)
    print("✓ ALL TESTS PASSED")
    print("=" * 70)
    
    return 0

if __name__ == "__main__":
    sys.exit(test_wintun_basic())
