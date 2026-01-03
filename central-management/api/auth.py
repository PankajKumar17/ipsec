"""
Authentication API Endpoints
"""

from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)

from database import db
from models.user import User, UserRole

bp = Blueprint('auth', __name__)


@bp.route('/login', methods=['POST'])
def login():
    """
    Authenticate user and return JWT tokens.
    
    Request Body:
        username: str
        password: str
    
    Returns:
        access_token: JWT access token
        refresh_token: JWT refresh token
        user: User information
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    username = data.get('username')
    password = data.get('password')
    
    if not username or not password:
        return jsonify({'status': 'error', 'message': 'Username and password required'}), 400
    
    user = User.get_by_username(username)
    
    if not user:
        return jsonify({'status': 'error', 'message': 'Invalid credentials'}), 401
    
    if not user.is_active:
        return jsonify({'status': 'error', 'message': 'Account is disabled'}), 401
    
    if user.is_locked:
        return jsonify({'status': 'error', 'message': 'Account is temporarily locked'}), 401
    
    if not user.check_password(password):
        user.record_failed_login()
        db.session.commit()
        return jsonify({'status': 'error', 'message': 'Invalid credentials'}), 401
    
    # Update login info
    user.update_login(request.remote_addr)
    db.session.commit()
    
    # Create tokens
    access_token = create_access_token(
        identity=user.id,
        additional_claims={'role': user.role.value}
    )
    refresh_token = create_refresh_token(identity=user.id)
    
    return jsonify({
        'status': 'success',
        'access_token': access_token,
        'refresh_token': refresh_token,
        'user': user.to_dict()
    })


@bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    """
    Refresh access token using refresh token.
    
    Returns:
        access_token: New JWT access token
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user or not user.is_active:
        return jsonify({'status': 'error', 'message': 'Invalid user'}), 401
    
    access_token = create_access_token(
        identity=user_id,
        additional_claims={'role': user.role.value}
    )
    
    return jsonify({
        'status': 'success',
        'access_token': access_token
    })


@bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """
    Logout user (token blacklisting would be implemented here).
    """
    # In production, implement token blacklisting with Redis
    return jsonify({
        'status': 'success',
        'message': 'Successfully logged out'
    })


@bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """
    Get current authenticated user information.
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404
    
    return jsonify({
        'status': 'success',
        'user': user.to_dict()
    })


@bp.route('/register', methods=['POST'])
def register():
    """
    Register a new user (admin only in production).
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    required_fields = ['username', 'email', 'password']
    for field in required_fields:
        if field not in data:
            return jsonify({'status': 'error', 'message': f'{field} is required'}), 400
    
    # Check if user exists
    if User.get_by_username(data['username']):
        return jsonify({'status': 'error', 'message': 'Username already exists'}), 409
    
    if User.get_by_email(data['email']):
        return jsonify({'status': 'error', 'message': 'Email already exists'}), 409
    
    # Create new user
    user = User(
        username=data['username'],
        email=data['email'],
        full_name=data.get('full_name'),
        role=UserRole(data.get('role', 'viewer'))
    )
    user.set_password(data['password'])
    
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'User registered successfully',
        'user': user.to_dict()
    }), 201


@bp.route('/change-password', methods=['POST'])
@jwt_required()
def change_password():
    """
    Change user password.
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404
    
    data = request.get_json()
    
    if not data.get('current_password') or not data.get('new_password'):
        return jsonify({'status': 'error', 'message': 'Current and new password required'}), 400
    
    if not user.check_password(data['current_password']):
        return jsonify({'status': 'error', 'message': 'Current password is incorrect'}), 401
    
    user.set_password(data['new_password'])
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Password changed successfully'
    })


@bp.route('/api-key', methods=['POST'])
@jwt_required()
def generate_api_key():
    """
    Generate a new API key for the current user.
    """
    user_id = get_jwt_identity()
    user = User.query.get(user_id)
    
    if not user:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404
    
    api_key = user.generate_api_key()
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'api_key': api_key,
        'message': 'Store this key securely. It will not be shown again.'
    })


@bp.route('/validate-token', methods=['GET'])
@jwt_required()
def validate_token():
    """
    Validate the current JWT token.
    """
    jwt_data = get_jwt()
    return jsonify({
        'status': 'success',
        'valid': True,
        'user_id': get_jwt_identity(),
        'role': jwt_data.get('role')
    })
