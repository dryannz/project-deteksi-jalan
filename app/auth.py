import secrets
from functools import wraps
from flask import session, redirect, url_for, abort, request, flash
from app.models import db, User


def current_user():
    uid = session.get('user_id')
    return db.session.get(User, uid) if uid else None


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for('web.login', next=request.path))
        return view(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def deco(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for('web.login', next=request.path))
            if user.role not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapper
    return deco


def csrf_token():
    if '_csrf' not in session:
        session['_csrf'] = secrets.token_hex(16)
    return session['_csrf']


def check_csrf():
    if request.method == 'POST':
        sent = request.form.get('csrf_token', '')
        if not sent or not secrets.compare_digest(sent, session.get('_csrf', '')):
            abort(400, 'Token CSRF tidak valid. Muat ulang halaman lalu coba lagi.')
