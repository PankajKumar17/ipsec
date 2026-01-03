
import sys
import os
import traceback
import uuid
import platform

# Add the parent directory to sys.path to allow imports
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.abspath(os.path.join(current_dir, '../../..'))
sys.path.insert(0, project_root)

print(f"Project root: {project_root}")

try:
    from agents.common.utils import get_os_info, get_hostname, get_ip_addresses, get_mac_addresses, generate_device_id
    print("Successfully imported agents.common.utils")
except ImportError as e:
    print(f"Failed to import agents.common.utils: {e}")
    sys.exit(1)

def test_memory():
    print("Testing memory collection...")
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        c_ulong = ctypes.c_ulong
        
        class MEMORYSTATUS(ctypes.Structure):
            _fields_ = [
                ('dwLength', c_ulong),
                ('dwMemoryLoad', c_ulong),
                ('dwTotalPhys', c_ulong),
                ('dwAvailPhys', c_ulong),
                ('dwTotalPageFile', c_ulong),
                ('dwAvailPageFile', c_ulong),
                ('dwTotalVirtual', c_ulong),
                ('dwAvailVirtual', c_ulong)
            ]
        
        mem = MEMORYSTATUS()
        mem.dwLength = ctypes.sizeof(MEMORYSTATUS)
        kernel32.GlobalMemoryStatus(ctypes.byref(mem))
        print(f"Memory: {mem.dwTotalPhys // (1024 * 1024)} MB")
    except Exception as e:
        print(f"Memory collection failed: {e}")
        traceback.print_exc()

def run_tests():
    print("Starting diagnostic tests...", flush=True)
    
    try:
        print("1. Testing get_os_info...", flush=True)
        print(f"Result: {get_os_info()}", flush=True)
    except Exception:
        traceback.print_exc()

    try:
        print("2. Testing get_hostname...", flush=True)
        print(f"Result: {get_hostname()}", flush=True)
    except Exception:
        traceback.print_exc()

    try:
        print("3. Testing get_ip_addresses...", flush=True)
        print(f"Result: {get_ip_addresses()}", flush=True)
    except Exception:
        traceback.print_exc()

    try:
        print("4. Testing get_mac_addresses...", flush=True)
        print(f"Result: {get_mac_addresses()}", flush=True)
    except Exception:
        traceback.print_exc()

    try:
        print("5. Testing memory collection...", flush=True)
        test_memory()
    except Exception:
        traceback.print_exc()

    try:
        print("6. Testing generate_device_id...", flush=True)
        print(f"Result 1: {generate_device_id()}", flush=True)
        print(f"Result 2: {generate_device_id()}", flush=True)
        print(f"Result 3: {generate_device_id()}", flush=True)
    except Exception:
        traceback.print_exc()

    print("Diagnostic tests completed.", flush=True)

if __name__ == "__main__":
    run_tests()
