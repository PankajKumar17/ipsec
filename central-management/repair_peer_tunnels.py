#!/usr/bin/env python3
"""Repair existing tunnels so endpoint agents can poll them.

- Ensures each tunnel has a PSK (if missing).
- Ensures a mirrored/peer tunnel exists on the opposite endpoint device (matched by IP).

This is intentionally lightweight and safe to re-run.
"""

from app import app, db
from models.tunnel import Tunnel
from models.device import Device

DEFAULT_PSK = "123"  # change if needed


def peer_signature(t: Tunnel):
    return (t.remote_gateway, t.local_address, t.ipsec_mode)


with app.app_context():
    tunnels = Tunnel.query.filter_by(is_active=True).all()
    print(f"Found {len(tunnels)} active tunnel(s)")

    created = 0
    updated_psk = 0

    for t in tunnels:
        if not t.psk:
            t.psk = DEFAULT_PSK
            updated_psk += 1

        # Find peer device by remote gateway IP
        peer_devices = Device.query.filter_by(ip_address=t.remote_gateway, is_active=True).all()
        if not peer_devices:
            continue

        # Prefer a macos device row if present, otherwise first
        peer_device = next((d for d in peer_devices if d.os_type.value == 'macos'), peer_devices[0])

        # See if a peer tunnel already exists for ANY device row with same IP
        peer_ids = [d.id for d in peer_devices]
        existing_peer = Tunnel.query.filter(
            Tunnel.is_active.is_(True),
            Tunnel.device_id.in_(peer_ids),
            Tunnel.local_address == t.remote_gateway,
            Tunnel.remote_gateway == t.local_address,
        ).first()

        if existing_peer:
            if not existing_peer.psk:
                existing_peer.psk = t.psk
                updated_psk += 1
            continue

        peer_name = f"{t.name}-peer"
        if len(peer_name) > 255:
            peer_name = peer_name[:255]

        peer = Tunnel(
            name=peer_name,
            device_id=peer_device.id,
            local_address=t.remote_gateway,
            local_subnet=t.remote_subnet,
            remote_gateway=t.local_address,
            remote_subnet=t.local_subnet,
            remote_id=t.local_address,
            ipsec_mode=t.ipsec_mode,
            encryption_algorithm=t.encryption_algorithm,
            integrity_algorithm=t.integrity_algorithm,
            dh_group=t.dh_group,
            psk=t.psk,
            policy_id=t.policy_id,
            auto_start=t.auto_start,
            config=(t.config or {})
        )
        db.session.add(peer)
        created += 1

    db.session.commit()

    print(f"Updated PSK on {updated_psk} tunnel(s)")
    print(f"Created {created} peer tunnel(s)")
