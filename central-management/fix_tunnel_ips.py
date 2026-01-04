from app import app, db
from models.tunnel import Tunnel
from models.device import Device

with app.app_context():
    # Get the device with the updated IP
    device = Device.query.get('1361ceed-f7e8-4bea-8872-ab420feb5a23')
    
    if device:
        print(f"Device: {device.name}")
        print(f"Device IP: {device.ip_address}")
        
        # Find all tunnels where local_address is the old IP
        old_ip = '169.254.225.16'
        tunnels = Tunnel.query.filter_by(local_address=old_ip).all()
        
        print(f"\nFound {len(tunnels)} tunnels with old IP {old_ip}")
        
        for tunnel in tunnels:
            print(f"\nUpdating tunnel: {tunnel.name}")
            print(f"  Old local_address: {tunnel.local_address}")
            print(f"  Old local_subnet: {tunnel.local_subnet}")
            
            # Update to device's current IP
            tunnel.local_address = device.ip_address
            tunnel.local_subnet = f"{device.ip_address}/32"
            
            print(f"  New local_address: {tunnel.local_address}")
            print(f"  New local_subnet: {tunnel.local_subnet}")
        
        db.session.commit()
        print(f"\n✓ Updated {len(tunnels)} tunnel(s) successfully")
    else:
        print("Device not found")
