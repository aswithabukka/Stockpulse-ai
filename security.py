"""
StockPulse Security Module
Handles authentication, session management, and passcode storage.
All credentials are stored locally as bcrypt hashes — never plaintext.
"""

import os
import json
import secrets
import bcrypt
from datetime import datetime, timedelta
from functools import wraps
from flask import session, redirect, url_for, request, jsonify

# Where the hashed passcode is stored (local only, never committed)
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), ".credentials.json")

# Session timeout in minutes
SESSION_TIMEOUT = 60


def is_setup_complete() -> bool:
    """Check if a passcode has been set up."""
    return os.path.exists(CREDENTIALS_FILE)


def setup_passcode(passcode: str) -> bool:
    """Hash and store a new passcode. Returns True on success."""
    if len(passcode) < 6:
        return False

    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(passcode.encode("utf-8"), salt)

    creds = {
        "passcode_hash": hashed.decode("utf-8"),
        "created_at": datetime.now().isoformat(),
        "failed_attempts": 0,
        "lockout_until": None
    }

    with open(CREDENTIALS_FILE, "w") as f:
        json.dump(creds, f, indent=2)

    # Restrict file permissions (owner read/write only)
    os.chmod(CREDENTIALS_FILE, 0o600)

    return True


def verify_passcode(passcode: str) -> dict:
    """
    Verify a passcode against the stored hash.
    Returns {"success": bool, "error": str|None, "locked": bool}
    """
    if not is_setup_complete():
        return {"success": False, "error": "No passcode set up", "locked": False}

    with open(CREDENTIALS_FILE, "r") as f:
        creds = json.load(f)

    # Check lockout
    lockout_until = creds.get("lockout_until")
    if lockout_until:
        lockout_time = datetime.fromisoformat(lockout_until)
        if datetime.now() < lockout_time:
            remaining = int((lockout_time - datetime.now()).total_seconds())
            return {
                "success": False,
                "error": f"Account locked. Try again in {remaining} seconds.",
                "locked": True
            }
        else:
            # Lockout expired, reset
            creds["failed_attempts"] = 0
            creds["lockout_until"] = None

    stored_hash = creds["passcode_hash"].encode("utf-8")
    if bcrypt.checkpw(passcode.encode("utf-8"), stored_hash):
        # Success — reset failed attempts
        creds["failed_attempts"] = 0
        creds["lockout_until"] = None
        _save_creds(creds)
        return {"success": True, "error": None, "locked": False}
    else:
        # Failed — increment counter
        creds["failed_attempts"] = creds.get("failed_attempts", 0) + 1

        # Lockout after 5 failed attempts (15 minutes)
        if creds["failed_attempts"] >= 5:
            creds["lockout_until"] = (datetime.now() + timedelta(minutes=15)).isoformat()
            _save_creds(creds)
            return {
                "success": False,
                "error": "Too many failed attempts. Locked for 15 minutes.",
                "locked": True
            }

        remaining = 5 - creds["failed_attempts"]
        _save_creds(creds)
        return {
            "success": False,
            "error": f"Wrong passcode. {remaining} attempts remaining.",
            "locked": False
        }


def change_passcode(old_passcode: str, new_passcode: str) -> dict:
    """Change the passcode. Requires old passcode for verification."""
    verify = verify_passcode(old_passcode)
    if not verify["success"]:
        return {"success": False, "error": verify["error"]}

    if len(new_passcode) < 6:
        return {"success": False, "error": "New passcode must be at least 6 characters"}

    if setup_passcode(new_passcode):
        return {"success": True, "error": None}
    return {"success": False, "error": "Failed to update passcode"}


def login_required(f):
    """Decorator to protect routes — redirects to login if not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("authenticated"):
            # Check if it's an API call
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required"}), 401
            return redirect(url_for("login_page"))

        # Check session timeout
        last_active = session.get("last_active")
        if last_active:
            last_active_time = datetime.fromisoformat(last_active)
            if datetime.now() - last_active_time > timedelta(minutes=SESSION_TIMEOUT):
                session.clear()
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Session expired"}), 401
                return redirect(url_for("login_page"))

        # Update last active time
        session["last_active"] = datetime.now().isoformat()
        return f(*args, **kwargs)
    return decorated


def sanitize_ticker(ticker: str) -> str:
    """
    Sanitize ticker input — only allow alphanumeric, dash, dot, caret.
    Prevents injection attacks when user input flows into API calls.
    """
    if not ticker:
        return ""
    # Strip whitespace, uppercase, keep only valid chars
    cleaned = "".join(c for c in ticker.strip().upper() if c.isalnum() or c in "-.")
    # Max length 10 (longest valid ticker)
    return cleaned[:10]


def _save_creds(creds: dict):
    """Save credentials back to file."""
    with open(CREDENTIALS_FILE, "w") as f:
        json.dump(creds, f, indent=2)
    os.chmod(CREDENTIALS_FILE, 0o600)
