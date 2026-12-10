import hashlib
import hmac
import os
import sqlite3
from typing import Optional, Tuple
from app.database.connection import get_connection

PBKDF2_PREFIX = "pbkdf2_sha256$"
PBKDF2_ITERATIONS = 200_000


def generate_salt() -> str:
    """Generates a secure 16-byte random hex string."""
    return os.urandom(16).hex()


def _legacy_sha256_hash(password: str, salt: str) -> str:
    """Legacy SHA-256 hash helper for verifying older accounts."""
    salted_bytes = (password + salt).encode("utf-8")
    return hashlib.sha256(salted_bytes).hexdigest()


def hash_password(password: str, salt: str) -> str:
    """Hashes password and salt using PBKDF2-HMAC-SHA256."""
    derived_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        PBKDF2_ITERATIONS,
    ).hex()
    return f"{PBKDF2_PREFIX}{derived_hash}"


def register_user(username: str, password: str) -> Tuple[bool, str]:
    """Validates inputs and saves new user to SQLite with salted hash."""
    clean_username = username.strip()
    if not clean_username or not password:
        return False, "Username and password cannot be empty."

    if len(clean_username) < 3:
        return False, "Username must be at least 3 characters."

    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    salt = generate_salt()
    pwd_hash = hash_password(password, salt)

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, password_hash, salt) VALUES (?, ?, ?)",
                (clean_username, pwd_hash, salt),
            )
            conn.commit()
        return True, "Registration successful! You can now log in."
    except sqlite3.IntegrityError:
        return False, "Username is already taken."
    except Exception as e:
        return False, f"Database error: {str(e)}"


def authenticate_user(username: str, password: str) -> Tuple[bool, Optional[int], str]:
    """
    Verifies user credentials.
    Returns: (is_authenticated, user_id, status_message)
    """
    clean_username = username.strip()
    if not clean_username or not password:
        return False, None, "Please fill in all fields."

    try:
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, password_hash, salt FROM users WHERE username = ?",
                (clean_username,),
            )
            user = cursor.fetchone()

            if not user:
                return False, None, "Invalid username or password."

            stored_hash = user["password_hash"]
            salt = user["salt"]

            if stored_hash.startswith(PBKDF2_PREFIX):
                computed_hash = hash_password(password, salt)
                if hmac.compare_digest(computed_hash, stored_hash):
                    return True, user["id"], "Login successful."
                return False, None, "Invalid username or password."

            # Legacy SHA-256 account: verify and transparently upgrade to PBKDF2
            legacy_hash = _legacy_sha256_hash(password, salt)
            if hmac.compare_digest(legacy_hash, stored_hash):
                upgraded_hash = hash_password(password, salt)
                cursor.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ?",
                    (upgraded_hash, user["id"]),
                )
                conn.commit()
                return True, user["id"], "Login successful."

            return False, None, "Invalid username or password."

    except Exception as e:
        return False, None, f"Database error: {str(e)}"