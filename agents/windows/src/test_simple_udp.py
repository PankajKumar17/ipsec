"""Simple packet forwarder test without dependencies"""
import socket
import struct
import time

def test_simple():
    print("Creating UDP sockets...")
    
    # Create peer socket (simulates remote peer)
    peer = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    peer.bind(('127.0.0.1', 5000))
    peer.settimeout(2)
    print("Peer listening on 127.0.0.1:5000")
    
    # Create client socket (simulates tunnel forwarder)
    client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    client.bind(('127.0.0.1', 5001))
    print("Client bound to 127.0.0.1:5001")
    
    # Send packet from client to peer
    test_data = b"Hello tunnel!"
    print(f"Sending: {test_data}")
    client.sendto(test_data, ('127.0.0.1', 5000))
    
    # Receive at peer
    data, addr = peer.recvfrom(1024)
    print(f"Peer received from {addr}: {data}")
    
    # Send response
    peer.sendto(b"Response!", addr)
    
    # Receive response at client
    client.settimeout(2)
    response, addr = client.recvfrom(1024)
    print(f"Client received from {addr}: {response}")
    
    peer.close()
    client.close()
    print("Test complete!")

if __name__ == '__main__':
    test_simple()
