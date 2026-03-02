from flask import Blueprint, request, jsonify, render_template, redirect, url_for, make_response
import bcrypt
import jwt
import datetime
from config import get_config
from db.dynamodb import create_user, get_user_by_email
from auth.decorators import token_required

config = get_config()
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET'])
def login_page():
    """Render login page."""
    return render_template('login.html')


@auth_bp.route('/register', methods=['GET'])
def register_page():
    """Render registration page."""
    return render_template('register.html')


@auth_bp.route('/api/auth/register', methods=['POST'])
def register():
    """
    Register a new user.
    ---
    tags:
      - Authentication
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - name
            - email
            - password
            - role
          properties:
            name:
              type: string
              example: John Doe
            email:
              type: string
              example: john@example.com
            password:
              type: string
              example: securepassword
            role:
              type: string
              enum: [admin, employee]
              example: employee
    responses:
      201:
        description: User registered successfully
      400:
        description: Missing required fields or email already exists
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    name = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    password = data.get('password', '')
    role = data.get('role', 'employee').lower()

    # Validation
    if not all([name, email, password]):
        return jsonify({'error': 'Name, email, and password are required'}), 400

    if role not in ['admin', 'employee']:
        return jsonify({'error': 'Role must be either admin or employee'}), 400

    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400

    # Check if user exists
    existing = get_user_by_email(email)
    if existing:
        return jsonify({'error': 'Email already registered'}), 400

    # Hash password
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    try:
        user = create_user(name, email, password_hash, role)
        user.pop('password', None)
        return jsonify({
            'message': 'User registered successfully',
            'user': user
        }), 201
    except Exception as e:
        return jsonify({'error': f'Registration failed: {str(e)}'}), 500


@auth_bp.route('/api/auth/login', methods=['POST'])
def login():
    """
    Login and get JWT token.
    ---
    tags:
      - Authentication
    parameters:
      - in: body
        name: body
        required: true
        schema:
          type: object
          required:
            - email
            - password
          properties:
            email:
              type: string
              example: john@example.com
            password:
              type: string
              example: securepassword
    responses:
      200:
        description: Login successful, returns JWT token
      401:
        description: Invalid credentials
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    email = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not all([email, password]):
        return jsonify({'error': 'Email and password are required'}), 400

    user = get_user_by_email(email)
    if not user:
        return jsonify({'error': 'Invalid email or password'}), 401

    # Verify password
    if not bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
        return jsonify({'error': 'Invalid email or password'}), 401

    # Generate JWT
    payload = {
        'userId': user['userId'],
        'email': user['email'],
        'name': user['name'],
        'role': user['role'],
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=config.JWT_EXPIRATION_HOURS)
    }
    token = jwt.encode(payload, config.JWT_SECRET_KEY, algorithm='HS256')

    response = make_response(jsonify({
        'message': 'Login successful',
        'token': token,
        'user': {
            'userId': user['userId'],
            'name': user['name'],
            'email': user['email'],
            'role': user['role']
        }
    }))
    response.set_cookie('token', token, httponly=True, max_age=86400)
    return response, 200


@auth_bp.route('/api/auth/logout', methods=['POST'])
def logout():
    """Logout and clear token cookie."""
    response = make_response(jsonify({'message': 'Logged out successfully'}))
    response.delete_cookie('token')
    return response, 200


@auth_bp.route('/api/auth/me', methods=['GET'])
@token_required
def get_me():
    """
    Get current user info.
    ---
    tags:
      - Authentication
    security:
      - Bearer: []
    responses:
      200:
        description: Current user info
    """
    return jsonify({'user': g.current_user}), 200


# Need to import g
from flask import g
