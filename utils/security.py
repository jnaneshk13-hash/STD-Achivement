"""CSRF protection, session helpers and role-based access decorators."""
import hmac
import secrets
from functools import wraps
from urllib.parse import urlparse

from flask import abort, flash, g, redirect, request, session, url_for

from .db import query_one

# Static mapping (never built from user input) -> safe to interpolate.
_USER_SQL = {
    "student": "SELECT student_id AS id, full_name, email, is_active FROM students WHERE student_id = %s",
    "faculty": "SELECT faculty_id AS id, full_name, email, is_active FROM faculty WHERE faculty_id = %s",
    "admin": "SELECT admin_id AS id, full_name, email, 1 AS is_active FROM admins WHERE admin_id = %s",
}


# ---------------------------------------------------------------- CSRF
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def verify_csrf():
    """Call from before_request for every state-changing method."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token", "")
        expected = session.get("_csrf", "")
        if not expected or not hmac.compare_digest(str(sent), expected):
            abort(400, description="Your session token expired. Please go back, refresh the page and try again.")


# ---------------------------------------------------------------- sessions
def login_user(role, user_id, name):
    session.clear()                      # drop any pre-login data (fixation defence)
    session.permanent = True
    session["role"] = role
    session["uid"] = user_id
    session["name"] = name
    csrf_token()


def logout_user():
    session.clear()


def is_safe_next(target):
    """Only allow redirects to local paths."""
    if not target:
        return False
    parts = urlparse(target)
    return not parts.netloc and not parts.scheme and target.startswith("/") and not target.startswith("//")


def home_for(role):
    return {"student": "student_dashboard", "faculty": "faculty_dashboard",
            "admin": "admin_dashboard"}.get(role, "index")


# ---------------------------------------------------------------- RBAC
def login_required(*roles):
    """Protect a route. `@login_required('faculty')` -> only faculty."""
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            role, uid = session.get("role"), session.get("uid")
            if role not in _USER_SQL or not uid:
                flash("Please sign in to continue.", "info")
                return redirect(url_for("login", next=request.path))
            if roles and role not in roles:
                abort(403)
            user = query_one(_USER_SQL[role], (uid,))
            if not user or not user["is_active"]:
                logout_user()
                flash("Your account is unavailable. Contact the administrator.", "error")
                return redirect(url_for("login"))
            user["role"] = role
            g.user = user
            return view(*args, **kwargs)
        return wrapper
    return decorator
