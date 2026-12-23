"""Authentication service for web app."""

import secrets
from datetime import datetime, timezone, timedelta
from typing import Optional
import logging

import bcrypt
import jwt

from ..session_settings import signing_key
from .models import User, Session, TokenPair
from .database import UserDatabase, get_user_db


logger = logging.getLogger(__name__)


# JWT Configuration
JWT_ALGORITHM = 'HS256'
JWT_SECRET_KEY = signing_key('JWT_SECRET', JWT_ALGORITHM)
ACCESS_TOKEN_EXPIRE_MINUTES = 15
REFRESH_TOKEN_EXPIRE_DAYS = 30

# Password Configuration
BCRYPT_ROUNDS = 12


class AuthenticationError(Exception):
    """Authentication failed."""
    pass


class AuthService:
    """Authentication and authorization service."""
    
    def __init__(self, db: Optional[UserDatabase] = None):
        """Initialize auth service.
        
        Args:
            db: User database instance (uses global if None)
        """
        self.db = db or get_user_db()
        self.logger = logging.getLogger(__name__)
    
    # Password Management
    
    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password using bcrypt.
        
        Args:
            password: Plain text password
            
        Returns:
            Bcrypt hash string
        """
        salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
        password_hash = bcrypt.hashpw(password.encode('utf-8'), salt)
        return password_hash.decode('utf-8')
    
    @staticmethod
    def verify_password(password: str, password_hash: str) -> bool:
        """Verify a password against its hash.
        
        Args:
            password: Plain text password
            password_hash: Bcrypt hash string
            
        Returns:
            True if password matches
        """
        try:
            return bcrypt.checkpw(
                password.encode('utf-8'),
                password_hash.encode('utf-8')
            )
        except Exception as e:
            logger.error(f"Password verification failed: {e}")
            return False
    
    # User Registration & Authentication
    
    def register_user(self, username: str, email: str, password: str) -> User:
        """Register a new user.
        
        Args:
            username: Unique username
            email: Unique email address
            password: Plain text password
            
        Returns:
            Created User instance
            
        Raises:
            ValueError: If username or email already exists
        """
        # Validate inputs
        if len(username) < 3:
            raise ValueError("Username must be at least 3 characters")
        if len(password) < 8 or len(password.encode("utf-8")) > 72:
            raise ValueError("Choose at least 8 characters and at most 72 UTF-8 bytes.")
        if '@' not in email:
            raise ValueError("Invalid email address")
        
        # Hash password
        password_hash = self.hash_password(password)
        
        # Create user
        user = self.db.create_user(
            username=username,
            email=email,
            password_hash=password_hash
        )
        
        self.logger.info(f"Registered new user: {username}")
        return user
    
    def authenticate_user(self, username_or_email: str, password: str) -> User:
        """Authenticate a user by username/email and password.
        
        Args:
            username_or_email: Username or email address
            password: Plain text password
            
        Returns:
            Authenticated User instance
            
        Raises:
            AuthenticationError: If authentication fails
        """
        # Try username first, then email
        user = self.db.get_user_by_username(username_or_email)
        if not user:
            user = self.db.get_user_by_email(username_or_email)
        
        if not user:
            raise AuthenticationError("Invalid credentials")
        
        if not user.is_active:
            raise AuthenticationError("Account is disabled")
        
        # Verify password
        if not self.verify_password(password, user.password_hash):
            raise AuthenticationError("Invalid credentials")
        
        # Update last login
        self.db.update_last_login(user.id)
        
        self.logger.info(f"User authenticated: {user.username}")
        return user
    
    # Token Management
    
    def create_tokens(self, user: User, device_info: Optional[str] = None,
                      ip_address: Optional[str] = None) -> TokenPair:
        """Issue a unique pair for this login, even on two devices in the same second."""
        pair = self._issue(user, device_info, ip_address)
        if not pair:
            raise AuthenticationError("Unable to start session")
        return pair

    def _issue(self, user: User, device_info: Optional[str], ip_address: Optional[str],
               *, replacing: Optional[str] = None) -> Optional[TokenPair]:
        if not user.is_active:
            return None
        sid = Session.generate_session_id()
        now = datetime.now(timezone.utc)
        access_lifetime = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_lifetime = timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)

        def issue(kind: str, lifetime: timedelta) -> tuple[str, Session]:
            expires = now + lifetime
            key = kind + "." + sid
            claims = {"sub": str(user.id), "type": kind, "exp": expires, "jti": key}
            if kind == "access":
                claims["username"] = user.username
            token = jwt.encode(claims, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
            return token, Session(
                id=key, user_id=user.id, token_hash=Session.hash_token(token),
                created_at=now, expires_at=expires, is_refresh_token=kind == "refresh",
                device_info=device_info, ip_address=ip_address,
            )

        access, short = issue("access", access_lifetime)
        refresh, long = issue("refresh", refresh_lifetime)
        if not self.db.store_sessions((short, long), replacing=replacing):
            return None
        return TokenPair(access, refresh, int(access_lifetime.total_seconds()), int(refresh_lifetime.total_seconds()))

    def verify_token(self, token: str, token_type: str = "access") -> Optional[dict]:
        """Require a verified token and its matching, unexpired server session."""
        if token_type not in ("access", "refresh"):
            return None
        try:
            payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM],
                                 options={"require": ["exp", "sub", "type", "jti"]})
        except jwt.InvalidTokenError:
            return None
        if payload["type"] != token_type or not payload["jti"].startswith(token_type + "."):
            return None
        row = self.db.get_session(payload["jti"])
        if (not row or not row.is_valid() or str(row.user_id) != payload["sub"] or
                row.is_refresh_token != (token_type == "refresh") or
                not secrets.compare_digest(row.token_hash, Session.hash_token(token))):
            return None
        return payload

    def refresh_tokens(self, refresh_token: str, device_info: Optional[str] = None,
                       ip_address: Optional[str] = None) -> Optional[TokenPair]:
        """Rotate a valid refresh token once, invalidating the previous pair."""
        payload = self.verify_token(refresh_token, token_type="refresh")
        if not payload:
            return None
        user = self.db.get_user_by_id(int(payload["sub"]))
        if not user or not user.is_active:
            return None
        return self._issue(user, device_info, ip_address, replacing=payload["jti"].split(".", 1)[1])

    def revoke_token(self, token: str) -> bool:
        """Logout via either credential closes this login only."""
        payload = self.verify_token(token) or self.verify_token(token, "refresh")
        return bool(payload and self.db.revoke_pair(payload["jti"].split(".", 1)[1]))

    def revoke_all_user_tokens(self, user_id: int) -> int:
        """Revoke all tokens for a user.
        
        Args:
            user_id: User ID
            
        Returns:
            Number of sessions deleted
        """
        return self.db.delete_user_sessions(user_id)
    
    # User Retrieval
    
    def get_current_user(self, token: str) -> Optional[User]:
        """Get user from access token.
        
        Args:
            token: Access token
            
        Returns:
            User instance or None
        """
        payload = self.verify_token(token, token_type='access')
        if not payload:
            return None
        
        user = self.db.get_user_by_id(int(payload['sub']))
        return user if user and user.is_active else None
    
    def cleanup_expired_sessions(self) -> int:
        """Clean up expired sessions.
        
        Returns:
            Number of sessions cleaned up
        """
        return self.db.cleanup_expired_sessions()


# Global auth service instance
_auth_service: Optional[AuthService] = None


def get_auth_service() -> AuthService:
    """Get global auth service instance.
    
    Returns:
        AuthService instance
    """
    global _auth_service
    
    if _auth_service is None:
        _auth_service = AuthService()
    
    return _auth_service


def reset_auth_service():
    """Reset global auth service (for testing)."""
    global _auth_service
    _auth_service = None
