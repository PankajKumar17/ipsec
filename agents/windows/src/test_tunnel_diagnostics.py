"""
Tunnel Diagnostics

Check tunnel status, adapter, routes, and connectivity.
"""

import os
import sys
import subprocess

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

def run_command(cmd, description):
    """Run a command and print output."""
    print(f"\n{'='*60}")
    print(f"{description}")
    print(f"{'='*60}")
    print(f"Command: {' '.join(cmd)}")
    print("-" * 60)
    
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=5
        )
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        print(f"Exit code: {result.returncode}")
    except Exception as e:
        print(f"ERROR: {e}")

def main():
    """Run diagnostics."""
    print("\n" + "="*60)
    print("TUNNEL DIAGNOSTICS")
    print("="*60)
    
    # Check adapter
    run_command(
        ['netsh', 'interface', 'show', 'interface'],
        "1. Network Adapters"
    )
    
    # Check UnifiedIPsec adapter specifically
    run_command(
        ['netsh', 'interface', 'ip', 'show', 'config', 'name=UnifiedIPsec'],
        "2. UnifiedIPsec Adapter Config"
    )
    
    # Check routes
    run_command(
        ['route', 'print'],
        "3. Routing Table"
    )
    
    # Check if we can reach the adapter IP
    run_command(
        ['ping', '-n', '1', '10.255.0.5'],
        "4. Ping Adapter IP (10.255.0.5)"
    )
    
    # Check if peer is reachable on regular network
    run_command(
        ['ping', '-n', '1', '192.168.223.206'],
        "5. Ping Peer Direct (192.168.223.206)"
    )
    
    # Check UDP connectivity to peer
    print(f"\n{'='*60}")
    print("6. Test UDP Socket to Peer")
    print(f"{'='*60}")
    
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(2)
        
        # Send test packet
        test_data = b"HELLO"
        sock.sendto(test_data, ('192.168.223.206', 5500))
        print(f"✓ Sent {len(test_data)} bytes to 192.168.223.206:5500")
        
        # Try to receive
        try:
            data, addr = sock.recvfrom(1024)
            print(f"✓ Received {len(data)} bytes from {addr}")
        except socket.timeout:
            print("✗ No response (timeout)")
        
        sock.close()
    except Exception as e:
        print(f"✗ UDP test failed: {e}")
    
    print("\n" + "="*60)
    print("Diagnostics complete")
    print("="*60)

if __name__ == "__main__":
    main()
