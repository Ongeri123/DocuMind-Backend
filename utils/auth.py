from jose import jwt, JWTError
from jose.exceptions import ExpiredSignatureError
import requests
import os
from flask import request, jsonify
from functools import wraps
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv('SUPABASE_URL')

def get_supabase_public_key(token):
    """Fetch the public key from Supabase JWKS endpoint"""
    jwks_url = f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json"
    jwks = requests.get(jwks_url).json()
    return jwks

def require_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth_header = request.headers.get('Authorization')

        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing authorization token'}), 401

        token = auth_header.split(' ')[1]

        try:
            jwks = get_supabase_public_key(token)
            payload = jwt.decode(
                token,
                jwks,
                algorithms=['ES256', 'RS256'],
                audience='authenticated'
            )
            request.user_id = payload.get('sub')
        except ExpiredSignatureError:
            return jsonify({'error': 'Token expired'}), 401
        except JWTError as e:
            print("JWT Error:", str(e))
            return jsonify({'error': 'Invalid token'}), 401

        return f(*args, **kwargs)
    return decorated