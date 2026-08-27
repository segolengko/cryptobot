from jose import jwt, JWTError
from datetime import datetime, timedelta
from fastapi import Request, HTTPException, status
from typing import Optional

ALGORITHM = "HS256"

def create_token(pin: str, secret_key: str) -> str:
    """Create JWT token from PIN"""
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode = {"sub": "admin", "exp": expire}
    encoded_jwt = jwt.encode(to_encode, secret_key, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str, secret_key: str) -> bool:
    """Verify JWT token"""
    try:
        payload = jwt.decode(token, secret_key, algorithms=[ALGORITHM])
        return payload.get("sub") == "admin"
    except JWTError:
        return False

async def get_current_user(request: Request) -> str:
    """FastAPI dependency to get current authenticated user"""
    token = request.cookies.get("auth_token")
    if not token:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
    
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )
    
    secret_key = request.app.state.settings.DASHBOARD_SECRET_KEY
    if not verify_token(token, secret_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    return "admin"
