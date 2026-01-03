"""
Certificates API Endpoints
"""

import os
from datetime import datetime
from flask import Blueprint, request, jsonify, send_file, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
import io

from database import db
from models.certificate import Certificate, CertificateType, CertificateStatus
from services.certificate_manager import CertificateManager
from services.crl_manager import CRLManager

bp = Blueprint('certificates', __name__)


def require_role(*roles):
    """Decorator to require specific roles."""
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            jwt_data = get_jwt()
            user_role = jwt_data.get('role', 'viewer')
            if user_role not in roles:
                return jsonify({'status': 'error', 'message': 'Insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@bp.route('', methods=['GET'])
@jwt_required()
def list_certificates():
    """
    List all certificates.
    
    Query Parameters:
        status: Filter by status (active, revoked, expired)
        type: Filter by type (ca, server, client, device)
        page: Page number
        per_page: Items per page
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    cert_type = request.args.get('type')
    
    query = Certificate.query
    
    if status:
        try:
            query = query.filter_by(status=CertificateStatus(status))
        except ValueError:
            pass
    
    if cert_type:
        try:
            query = query.filter_by(cert_type=CertificateType(cert_type))
        except ValueError:
            pass
    
    pagination = query.order_by(Certificate.common_name).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'status': 'success',
        'certificates': [c.to_dict() for c in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })


@bp.route('/generate', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def generate_certificate():
    """
    Generate a new certificate.
    
    Request Body:
        common_name: Certificate common name (required)
        cert_type: Certificate type (device, client, server)
        device_id: Associated device ID (for device certs)
        validity_days: Certificate validity period
        san: Subject Alternative Names (list)
        key_size: Key size (2048, 4096)
    """
    data = request.get_json()
    
    if not data or 'common_name' not in data:
        return jsonify({'status': 'error', 'message': 'common_name is required'}), 400
    
    config = current_app.config.get('IPSEC_CONFIG', {})
    cert_manager = CertificateManager(config.get('pki', {}))
    
    try:
        cert_type = CertificateType(data.get('cert_type', 'device'))
    except ValueError:
        return jsonify({'status': 'error', 'message': 'Invalid certificate type'}), 400
    
    try:
        result = cert_manager.generate_certificate(
            common_name=data['common_name'],
            cert_type=cert_type,
            device_id=data.get('device_id'),
            validity_days=data.get('validity_days', 365),
            san=data.get('san', []),
            key_size=data.get('key_size', 4096)
        )
        
        return jsonify({
            'status': 'success',
            'message': 'Certificate generated successfully',
            'certificate': result['certificate'].to_dict(),
            'private_key': result['private_key_pem']  # Send once, securely
        }), 201
        
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@bp.route('/<cert_id>', methods=['GET'])
@jwt_required()
def get_certificate(cert_id):
    """
    Get certificate details by ID.
    """
    certificate = Certificate.query.get(cert_id)
    
    if not certificate:
        return jsonify({'status': 'error', 'message': 'Certificate not found'}), 404
    
    include_pem = request.args.get('include_pem', 'false').lower() == 'true'
    
    return jsonify({
        'status': 'success',
        'certificate': certificate.to_dict(include_pem=include_pem)
    })


@bp.route('/<cert_id>/download', methods=['GET'])
@jwt_required()
def download_certificate(cert_id):
    """
    Download certificate in PEM format.
    """
    certificate = Certificate.query.get(cert_id)
    
    if not certificate:
        return jsonify({'status': 'error', 'message': 'Certificate not found'}), 404
    
    # Create a BytesIO object for the PEM data
    pem_data = io.BytesIO(certificate.certificate_pem.encode('utf-8'))
    
    return send_file(
        pem_data,
        mimetype='application/x-pem-file',
        as_attachment=True,
        download_name=f'{certificate.common_name}.pem'
    )


@bp.route('/<cert_id>/revoke', methods=['DELETE'])
@jwt_required()
@require_role('admin')
def revoke_certificate(cert_id):
    """
    Revoke a certificate.
    
    Request Body:
        reason: Revocation reason
    """
    certificate = Certificate.query.get(cert_id)
    
    if not certificate:
        return jsonify({'status': 'error', 'message': 'Certificate not found'}), 404
    
    if certificate.status == CertificateStatus.REVOKED:
        return jsonify({'status': 'error', 'message': 'Certificate already revoked'}), 400
    
    data = request.get_json() or {}
    reason = data.get('reason', 'unspecified')
    
    certificate.revoke(reason)
    db.session.commit()
    
    # Update CRL
    config = current_app.config.get('IPSEC_CONFIG', {})
    cert_manager = CertificateManager(config.get('pki', {}))
    cert_manager.update_crl()
    
    return jsonify({
        'status': 'success',
        'message': 'Certificate revoked successfully',
        'certificate': certificate.to_dict()
    })


@bp.route('/ca', methods=['GET'])
@jwt_required()
def get_ca_certificate():
    """
    Get the CA certificate.
    """
    config = current_app.config.get('IPSEC_CONFIG', {})
    ca_cert_path = config.get('pki', {}).get('ca_cert')
    
    if not ca_cert_path or not os.path.exists(ca_cert_path):
        return jsonify({'status': 'error', 'message': 'CA certificate not found'}), 404
    
    with open(ca_cert_path, 'r') as f:
        ca_cert_pem = f.read()
    
    return jsonify({
        'status': 'success',
        'ca_certificate': ca_cert_pem
    })


@bp.route('/ca/download', methods=['GET'])
def download_ca_certificate():
    """
    Download the CA certificate (public endpoint).
    """
    config = current_app.config.get('IPSEC_CONFIG', {})
    ca_cert_path = config.get('pki', {}).get('ca_cert')
    
    if not ca_cert_path or not os.path.exists(ca_cert_path):
        return jsonify({'status': 'error', 'message': 'CA certificate not found'}), 404
    
    return send_file(
        ca_cert_path,
        mimetype='application/x-pem-file',
        as_attachment=True,
        download_name='ca-cert.pem'
    )


@bp.route('/expiring', methods=['GET'])
@jwt_required()
def get_expiring_certificates():
    """
    Get certificates expiring within specified days.
    
    Query Parameters:
        days: Number of days to check (default: 30)
    """
    days = request.args.get('days', 30, type=int)
    
    expiring = Certificate.get_expiring_certificates(days)
    
    return jsonify({
        'status': 'success',
        'days': days,
        'expiring_certificates': [c.to_dict() for c in expiring],
        'count': len(expiring)
    })


@bp.route('/verify', methods=['POST'])
@jwt_required()
def verify_certificate():
    """
    Verify a certificate against the CA.
    
    Request Body:
        certificate_pem: Certificate in PEM format
    """
    data = request.get_json()
    
    if not data or 'certificate_pem' not in data:
        return jsonify({'status': 'error', 'message': 'certificate_pem is required'}), 400
    
    config = current_app.config.get('IPSEC_CONFIG', {})
    cert_manager = CertificateManager(config.get('pki', {}))
    
    try:
        result = cert_manager.verify_certificate(data['certificate_pem'])
        return jsonify({
            'status': 'success',
            'valid': result['valid'],
            'subject': result.get('subject'),
            'issuer': result.get('issuer'),
            'not_before': result.get('not_before'),
            'not_after': result.get('not_after'),
            'is_revoked': result.get('is_revoked', False)
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'valid': False,
            'message': str(e)
        }), 400


@bp.route('/summary', methods=['GET'])
@jwt_required()
def get_certificates_summary():
    """
    Get summary of all certificates.
    """
    total = Certificate.query.count()
    active = Certificate.query.filter_by(status=CertificateStatus.ACTIVE).count()
    revoked = Certificate.query.filter_by(status=CertificateStatus.REVOKED).count()
    expired = Certificate.query.filter_by(status=CertificateStatus.EXPIRED).count()
    
    expiring_30 = len(Certificate.get_expiring_certificates(30))
    expiring_7 = len(Certificate.get_expiring_certificates(7))
    
    # Count by type
    type_counts = {}
    for cert_type in CertificateType:
        count = Certificate.query.filter_by(cert_type=cert_type).count()
        if count > 0:
            type_counts[cert_type.value] = count
    
    return jsonify({
        'status': 'success',
        'summary': {
            'total': total,
            'by_status': {
                'active': active,
                'revoked': revoked,
                'expired': expired
            },
            'by_type': type_counts,
            'expiring': {
                'within_7_days': expiring_7,
                'within_30_days': expiring_30
            }
        }
    })


@bp.route('/crl', methods=['GET'])
def get_crl():
    """
    Get Certificate Revocation List (CRL).
    
    Public endpoint - no authentication required.
    """
    config = current_app.config.get('IPSEC_CONFIG', {})
    pki_config = config.get('pki', {})
    
    crl_manager = CRLManager(
        ca_cert_path=pki_config.get('ca_cert', '/etc/ipsec/pki/ca/ca-cert.pem'),
        ca_key_path=pki_config.get('ca_key', '/etc/ipsec/pki/ca/ca-key.pem'),
        crl_path=pki_config.get('crl_path', '/etc/ipsec/pki/crl/ca-crl.pem')
    )
    
    try:
        crl_data = crl_manager.get_crl()
        
        if crl_data:
            return crl_data, 200, {
                'Content-Type': 'application/x-pem-file',
                'Content-Disposition': 'inline; filename=ca-crl.pem'
            }
        else:
            return jsonify({
                'status': 'error',
                'message': 'CRL not found'
            }), 404
            
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@bp.route('/crl/regenerate', methods=['POST'])
@jwt_required()
@require_role('admin')
def regenerate_crl():
    """
    Regenerate CRL from current revoked certificates.
    """
    config = current_app.config.get('IPSEC_CONFIG', {})
    pki_config = config.get('pki', {})
    
    crl_manager = CRLManager(
        ca_cert_path=pki_config.get('ca_cert', '/etc/ipsec/pki/ca/ca-cert.pem'),
        ca_key_path=pki_config.get('ca_key', '/etc/ipsec/pki/ca/ca-key.pem'),
        crl_path=pki_config.get('crl_path', '/etc/ipsec/pki/crl/ca-crl.pem')
    )
    
    try:
        crl_path = crl_manager.save_crl()
        
        return jsonify({
            'status': 'success',
            'message': 'CRL regenerated successfully',
            'path': crl_path
        })
        
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500
