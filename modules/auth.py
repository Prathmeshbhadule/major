"""
ForestGuard AI - Authentication Module
Handles salted PBKDF2 password hashing, user registration, login verification,
and default demonstration analyst provisioning backed by SQLite.
"""

import os
import re
import uuid
import hmac
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Tuple

from modules.database import create_user, get_user_by_email

logger = logging.getLogger("ForestGuard.Auth")

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DEMO_USER_EMAIL = "analyst@forestguard.in"
DEMO_USER_PASSWORD = os.environ.get("FORESTWATCH_DEMO_PASSWORD", "Forest@2026")


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hashes a plaintext password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt_bytes = salt if salt is not None else os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt_bytes, 200_000)
    return f"{salt_bytes.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verifies a plaintext password against a stored 'salt_hex$hash_hex' string."""
    if not password or not stored_hash or "$" not in stored_hash:
        return False
    try:
        salt_hex, expected_hex = stored_hash.split("$", 1)
        salt_bytes = bytes.fromhex(salt_hex)
        candidate = hash_password(password, salt=salt_bytes)
        _, candidate_hex = candidate.split("$", 1)
        return hmac.compare_digest(candidate_hex, expected_hex)
    except (ValueError, TypeError):
        return False


def _sanitize_user(user_row: Dict[str, Any]) -> Dict[str, Any]:
    """Removes sensitive credential fields before storing user data in session state."""
    return {
        "user_id": user_row.get("user_id"),
        "full_name": user_row.get("full_name"),
        "email": user_row.get("email"),
        "role": user_row.get("role", "Forest Analyst"),
        "preferred_theme": user_row.get("preferred_theme"),
        "created_at": user_row.get("created_at")
    }


def ensure_default_demo_user(db_path: Optional[str] = None) -> None:
    """Seeds the default demonstration analyst account if it does not yet exist."""
    if get_user_by_email(DEMO_USER_EMAIL, db_path=db_path) is None:
        create_user(
            {
                "user_id": "USR-DEMO-01",
                "full_name": "Demo Forest Analyst",
                "email": DEMO_USER_EMAIL,
                "role": "Forest Analyst",
                "password_hash": hash_password(DEMO_USER_PASSWORD),
                "preferred_theme": "Light",
                "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
            },
            db_path=db_path
        )


def register_user(
    full_name: str,
    email: str,
    password: str,
    role: str = "Forest Analyst",
    preferred_theme: str = "Light",
    db_path: Optional[str] = None
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Validates inputs and registers a new user in SQLite."""
    clean_name = (full_name or "").strip()
    clean_email = (email or "").strip().lower()

    if len(clean_name) < 2:
        return False, "Please enter your full name (at least 2 characters).", None
    if not EMAIL_REGEX.match(clean_email):
        return False, "Please enter a valid email address.", None
    if not password or len(password) < 6:
        return False, "Password must be at least 6 characters long.", None

    if get_user_by_email(clean_email, db_path=db_path) is not None:
        return False, "An account with this email already exists. Please sign in instead.", None

    user_record = {
        "user_id": f"USR-{uuid.uuid4().hex[:8].upper()}",
        "full_name": clean_name,
        "email": clean_email,
        "role": role or "Forest Analyst",
        "password_hash": hash_password(password),
        "preferred_theme": preferred_theme,
        "created_at": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
    }

    if not create_user(user_record, db_path=db_path):
        return False, "Could not create user account due to a database error.", None

    logger.info("Registered new user account: %s (%s)", clean_email, role)
    return True, "Account registered successfully.", _sanitize_user(user_record)


def authenticate_user(
    email: str,
    password: str,
    db_path: Optional[str] = None
) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """Authenticates a user against SQLite credentials."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return False, "Please enter both email and password.", None

    user_row = get_user_by_email(clean_email, db_path=db_path)
    if user_row is None or not verify_password(password, user_row.get("password_hash", "")):
        return False, "Invalid email or password.", None

    logger.info("User signed in: %s", clean_email)
    return True, "Signed in successfully.", _sanitize_user(user_row)
