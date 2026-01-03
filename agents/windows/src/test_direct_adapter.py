"""
Send a raw IP packet directly to the Wintun adapter
"""
import sys
import os
import time

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from wintun_adapter import WintunAdapter
from packet_forwarder import TunnelPacketForwarder

WINTUN_DLL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))

def test_direct_send():
    """Test sending a packet directly through the adapter."""
    
    print("Initializing Wintun adapter...")
    adapter = WintunAdapter(WINTUN_DLL_PATH)
    
    if not adapter.create_adapter("UnifiedIPsec", "IPsec"):
        print("✗ Failed to create adapter")
        return
    
    print("✓ Adapter created")
    
    if not adapter.start_session():
        print("✗ Failed to start session")
        return
    
    print("✓ Session started")
    
    # Initialize forwarder
    print("\nInitializing packet forwarder...")
    forwarder = TunnelPacketForwarder()
    forwarder.add_tunnel("test-tunnel-001", "127.0.0.1", 5500)
    
    print("✓ Forwarder ready")
    
    # Set up bidirectional forwarding
    packets_from_adapter = []
    
    def handle_from_adapter(packet):
        print(f"  → Adapter sent packet: {len(packet)} bytes")
        packets_from_adapter.append(packet)
        forwarder.forward_packet_to_peer("test-tunnel-001", packet)
    
    def handle_to_adapter(packet):
        print(f"  ← Received from peer: {len(packet)} bytes")
        adapter.send_packet(packet)
    
    adapter.set_packet_callback(handle_from_adapter)
    forwarder.set_packet_to_adapter_callback(handle_to_adapter)
    
    # Start reading
    adapter.start_reading()
    
    print("\n" + "="*60)
    print("Adapter is ready and listening for packets")
    print("Try: ping 10.255.0.6")
    print("Press Ctrl+C to stop")
    print("="*60)
    
    try:
        while True:
            time.sleep(1)
            
            # Show stats
            stats = forwarder.get_tunnel_stats("test-tunnel-001")
            if stats:
                print(f"\r[Stats] Adapter→Peer: {len(packets_from_adapter)} | "
                      f"Peer: TX={stats['packets_sent']} RX={stats['packets_received']}",
                      end='', flush=True)
    
    except KeyboardInterrupt:
        print("\n\nShutting down...")
        adapter.close_adapter()
        forwarder.shutdown()

if __name__ == "__main__":
    test_direct_send()
