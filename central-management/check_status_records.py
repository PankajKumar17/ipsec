
from app import app, db
from models.tunnel import TunnelStatus, Tunnel

with app.app_context():
    count = TunnelStatus.query.count()
    print(f"Total TunnelStatus records: {count}")
    
    tunnels = Tunnel.query.all()
    for t in tunnels:
        s_count = TunnelStatus.query.filter_by(tunnel_id=t.id).count()
        print(f"Tunnel {t.name} ({t.id}): {s_count} status records")
        
        # Show last few
        last_few = TunnelStatus.query.filter_by(tunnel_id=t.id).order_by(TunnelStatus.recorded_at.desc()).limit(3).all()
        for s in last_few:
            print(f"  - {s.recorded_at}: In={s.bytes_in}, Out={s.bytes_out}")
