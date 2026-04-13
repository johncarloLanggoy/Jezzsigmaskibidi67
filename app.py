from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import hashlib
import os
import jwt
import sqlite3
import secrets
import re
from datetime import datetime, timedelta, timezone
from functools import wraps

app = Flask(__name__)
app.secret_key = os.urandom(24)

# ── JWT Configuration ────────────────────────────────────────────────
JWT_SECRET = "your-super-secret-jwt-key-change-in-production"
JWT_ALGORITHM = "HS256"
JWT_EXPIRY_HOURS = 1

# ── Login Attempt Limiter Config ─────────────────────────────────────
MAX_ATTEMPTS = 5
LOCKOUT_MINUTES = 15

# ── Database Setup ────────────────────────────────────────────────────
DB_FILE = "secure_auth.db"

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize SQLite database with all required tables."""
    conn = get_db()
    c = conn.cursor()

    # Users table with role support
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            salt TEXT NOT NULL,
            hashed_password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        )
    """)

    # Login attempts table
    c.execute("""
        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            attempt_time TEXT NOT NULL,
            success INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Password reset tokens table
    c.execute("""
        CREATE TABLE IF NOT EXISTS reset_tokens (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            token TEXT UNIQUE NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Ensure a default admin account exists
    c.execute("SELECT id FROM users WHERE username='admin'")
    if not c.fetchone():
        salt = generate_salt()
        c.execute(
            "INSERT INTO users (username, salt, hashed_password, role, created_at) VALUES (?,?,?,?,?)",
            ("admin", salt, hash_password("Admin@1234", salt), "admin",
             datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )

    conn.commit()
    conn.close()

# ── Crypto Helpers ────────────────────────────────────────────────────
def generate_salt():
    return os.urandom(32).hex()

def hash_password(password, salt):
    return hashlib.sha256((password + salt).encode()).hexdigest()

def is_strong_password(password):
    """Returns (ok, error_message). Enforces strong password rules."""
    if len(password) < 8:
        return False, 'Password must be at least 8 characters.'
    if not re.search(r'[A-Z]', password):
        return False, 'Password must contain at least one uppercase letter.'
    if not re.search(r'[a-z]', password):
        return False, 'Password must contain at least one lowercase letter.'
    if not re.search(r'[0-9]', password):
        return False, 'Password must contain at least one number.'
    if not re.search(r'[^A-Za-z0-9]', password):
        return False, 'Password must contain at least one special character.'
    return True, ''

# ── Login Attempt Limiter ─────────────────────────────────────────────
def record_attempt(username, success):
    conn = get_db()
    conn.execute(
        "INSERT INTO login_attempts (username, attempt_time, success) VALUES (?,?,?)",
        (username, datetime.now(timezone.utc).isoformat(), int(success))
    )
    conn.commit()
    conn.close()

def get_lockout_status(username):
    """Returns (is_locked, remaining_seconds, failed_count)."""
    conn = get_db()
    window_start = (datetime.now(timezone.utc) - timedelta(minutes=LOCKOUT_MINUTES)).isoformat()

    # Count recent failures
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM login_attempts WHERE username=? AND attempt_time>? AND success=0",
        (username, window_start)
    ).fetchone()
    failed_count = row["cnt"]

    remaining = 0
    is_locked = False
    if failed_count >= MAX_ATTEMPTS:
        # Find the time of the Nth failure
        nth = conn.execute(
            "SELECT attempt_time FROM login_attempts WHERE username=? AND attempt_time>? AND success=0 "
            "ORDER BY attempt_time ASC LIMIT 1 OFFSET ?",
            (username, window_start, MAX_ATTEMPTS - 1)
        ).fetchone()
        if nth:
            lock_start = datetime.fromisoformat(nth["attempt_time"])
            unlock_at = lock_start + timedelta(minutes=LOCKOUT_MINUTES)
            now = datetime.now(timezone.utc)
            if now < unlock_at:
                is_locked = True
                remaining = int((unlock_at - now).total_seconds())

    conn.close()
    return is_locked, remaining, failed_count

# ── JWT Authentication ────────────────────────────────────────────────
def generate_jwt(username, role):
    payload = {
        "sub": username,
        "role": role,
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRY_HOURS)
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt(token):
    try:
        return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def jwt_required(f):
    """Decorator: protects routes by requiring a valid JWT in the session."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = session.get("jwt_token")
        if not token:
            return redirect(url_for("login"))
        payload = verify_jwt(token)
        if not payload:
            session.clear()
            return redirect(url_for("login"))
        request.current_user = payload
        return f(*args, **kwargs)
    return decorated

# ── Role-Based Access Control ────────────────────────────────────────
def role_required(*roles):
    """Decorator: restricts a route to users with specific roles."""
    def decorator(f):
        @wraps(f)
        @jwt_required
        def decorated(*args, **kwargs):
            if request.current_user.get("role") not in roles:
                return jsonify({"success": False, "message": "Access denied: insufficient permissions."}), 403
            return f(*args, **kwargs)
        return decorated
    return decorator

# ── Routes ─────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = request.get_json()
        username = data.get("username", "").strip()
        password = data.get("password", "")

        if not username or not password:
            return jsonify({"success": False, "message": "All fields are required."})
        ok, err = is_strong_password(password)
        if not ok:
            return jsonify({"success": False, "message": err})

        conn = get_db()
        existing = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
        if existing:
            conn.close()
            return jsonify({"success": False, "message": "Username already exists!"})

        salt = generate_salt()
        hashed = hash_password(password, salt)
        conn.execute(
            "INSERT INTO users (username, salt, hashed_password, role, created_at) VALUES (?,?,?,?,?)",
            (username, salt, hashed, "user", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
        conn.commit()
        conn.close()
        return jsonify({"success": True, "message": "Registration successful!"})

    return render_template('register.html')

@app.route('/login', methods=["GET", "POST"])
def login():
    if request.method == "POST":
        data = request.get_json()
        username = data.get("username", "").strip()
        password = data.get("password", "")

        # Check lockout
        is_locked, remaining, failed_count = get_lockout_status(username)
        if is_locked:
            mins = remaining // 60
            secs = remaining % 60
            return jsonify({
                "success": False,
                "message": f"Account locked. Try again in {mins}m {secs}s.",
                "locked": True,
                "remaining": remaining
            })

        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        conn.close()

        if not user:
            record_attempt(username, False)
            return jsonify({"success": False, "message": "Invalid username or password!"})

        input_hash = hash_password(password, user["salt"])
        if input_hash != user["hashed_password"]:
            record_attempt(username, False)
            attempts_left = MAX_ATTEMPTS - (failed_count + 1)
            msg = "Invalid username or password!"
            if attempts_left > 0:
                msg += f" {attempts_left} attempt(s) remaining."
            else:
                msg = f"Account locked for {LOCKOUT_MINUTES} minutes."
            return jsonify({"success": False, "message": msg})

        # Success — issue JWT
        record_attempt(username, True)
        token = generate_jwt(username, user["role"])
        session["jwt_token"] = token
        session["username"] = username
        session["role"] = user["role"]
        return jsonify({
            "success": True,
            "message": "Login successful!",
            "token": token,
            "role": user["role"]
        })

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
@jwt_required
def dashboard():
    user = request.current_user
    # Sample data for dashboard
    sample_pets = [
        {"name": "Buddy", "owner": "Juan Dela Cruz", "status": "Healthy", "last_checkup": "2026-03-15"},
        {"name": "Max", "owner": "Maria Santos", "status": "Needs Vaccine", "last_checkup": "2026-02-28"},
        {"name": "Luna", "owner": "Carlos Reyes", "status": "Healthy", "last_checkup": "2026-03-20"},
        {"name": "Rocky", "owner": "Ana Martinez", "status": "Under Treatment", "last_checkup": "2026-03-10"},
        {"name": "Bella", "owner": "John Smith", "status": "Healthy", "last_checkup": "2026-03-18"}
    ]
    return render_template('dashboard.html', 
                         username=user["sub"], 
                         role=user["role"],
                         total_customers=145,
                         total_pets=267,
                         vaccinations_due=23,
                         recent_pets=sample_pets)

@app.route('/admin')
@role_required("admin")
def admin_panel():
    conn = get_db()
    users = conn.execute("SELECT id, username, role, created_at FROM users").fetchall()
    conn.close()
    return render_template('admin.html', users=[dict(u) for u in users])

@app.route('/api/users')
@role_required("admin")
def api_users():
    conn = get_db()
    users = conn.execute("SELECT id, username, role, created_at FROM users").fetchall()
    conn.close()
    return jsonify({"success": True, "users": [dict(u) for u in users]})

@app.route('/api/promote', methods=["POST"])
@role_required("admin")
def promote_user():
    data = request.get_json()
    target = data.get("username")
    new_role = data.get("role", "user")
    if new_role not in ("user", "admin"):
        return jsonify({"success": False, "message": "Invalid role."})
    conn = get_db()
    conn.execute("UPDATE users SET role=? WHERE username=?", (new_role, target))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": f"{target} is now a {new_role}."})

@app.route('/forgot-password', methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        data = request.get_json()
        username = data.get("username", "").strip()

        conn = get_db()
        user = conn.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()

        if user:
            token = secrets.token_urlsafe(32)
            expires_at = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
            conn.execute(
                "INSERT INTO reset_tokens (username, token, expires_at, used) VALUES (?,?,?,0)",
                (username, token, expires_at)
            )
            conn.commit()
            reset_link = f"http://localhost:5000/reset-password?token={token}"
            conn.close()
            return jsonify({
                "success": True,
                "message": "If that username exists, a reset link has been generated.",
                "reset_link": reset_link
            })
        conn.close()
        return jsonify({"success": True, "message": "If that username exists, a reset link has been generated."})

    return render_template('forgot_password.html')

@app.route('/reset-password', methods=["GET", "POST"])
def reset_password():
    if request.method == "GET":
        token = request.args.get("token", "")
        return render_template('reset_password.html', token=token)

    data = request.get_json()
    token = data.get("token", "")
    new_password = data.get("password", "")

    ok, err = is_strong_password(new_password)
    if not ok:
        return jsonify({"success": False, "message": err})

    conn = get_db()
    record = conn.execute(
        "SELECT * FROM reset_tokens WHERE token=? AND used=0", (token,)
    ).fetchone()

    if not record:
        conn.close()
        return jsonify({"success": False, "message": "Invalid or already-used reset token."})

    expires_at = datetime.fromisoformat(record["expires_at"])
    if datetime.now(timezone.utc) > expires_at:
        conn.close()
        return jsonify({"success": False, "message": "Reset token has expired. Please request a new one."})

    # Update password
    salt = generate_salt()
    hashed = hash_password(new_password, salt)
    conn.execute("UPDATE users SET salt=?, hashed_password=? WHERE username=?",
                 (salt, hashed, record["username"]))
    conn.execute("UPDATE reset_tokens SET used=1 WHERE token=?", (token,))
    conn.commit()
    conn.close()
    return jsonify({"success": True, "message": "Password reset successful! You can now sign in."})

@app.route('/api/verify-token', methods=["POST"])
def verify_token():
    data = request.get_json()
    token = data.get("token", "")
    payload = verify_jwt(token)
    if payload:
        return jsonify({"success": True, "payload": payload})
    return jsonify({"success": False, "message": "Invalid or expired token."})

if __name__ == "__main__":
    init_db()
    app.run(debug=True)