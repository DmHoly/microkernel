"""Local accounts, salted scrypt passwords, revocable opaque cookie sessions, guests, audit trail."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import re
import secrets
import time
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
from starlette.responses import JSONResponse, Response

COOKIE = 'ukernel_session'
GUEST_SESSION = '@guest'
USERNAME_PATTERN = r'^[A-Za-z0-9][A-Za-z0-9_.@-]{0,63}$'  # anchored: pydantic patterns are searches, not full matches
USERNAME = re.compile(USERNAME_PATTERN)
LOOPBACK = ('127.0.0.1', '::1', 'localhost')
MIN_PASSWORD, MAX_PASSWORD = 12, 256
AUDIT_LIMIT = 5000


def password_hash(password: str, salt: str | None = None) -> str:
    raw_salt = bytes.fromhex(salt) if salt else secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=raw_salt, n=16384, r=8, p=1, dklen=32)
    return raw_salt.hex() + ':' + digest.hex()


def verify(password: str, encoded: str) -> bool:
    try:
        return hmac.compare_digest(password_hash(password, encoded.split(':', 1)[0]), encoded)
    except (ValueError, TypeError):
        return False


def account_record(password: str, permissions: list[str], role: str | None = None, active: bool = True) -> dict[str, Any]:
    """The stored shape of an account; shared by the CLI, the setup flow and the accounts API."""
    role = role or ('admin' if '*' in permissions else 'custom')
    return {'password': password_hash(password), 'permissions': permissions, 'role': role, 'active': active, 'created': int(time.time())}


def role_of(record: dict[str, Any]) -> str:
    return record.get('role') or ('admin' if '*' in record['permissions'] else 'custom')


class Login(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


class Setup(BaseModel):
    username: str = Field(pattern=USERNAME_PATTERN)
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class PasswordChange(BaseModel):
    current: str = Field(min_length=1, max_length=MAX_PASSWORD)
    new: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


class Throttle:
    """In-process login throttle: `limit` failures per `window` seconds per key. Not shared across workers."""

    def __init__(self, limit: int = 5, window: int = 300) -> None:
        self.limit, self.window = limit, window
        self.failures: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        now = time.time()
        recent = [t for t in self.failures.get(key, []) if now - t < self.window]
        if recent:
            self.failures[key] = recent
        else:
            self.failures.pop(key, None)
        return recent

    def retry_after(self, key: str) -> int:
        recent = self._recent(key)
        if len(recent) < self.limit:
            return 0
        return max(1, int(self.window - (time.time() - recent[0])))

    def fail(self, key: str) -> None:
        if len(self.failures) > 10000:
            self.failures.clear()
        self.failures.setdefault(key, []).append(time.time())

    def clear(self, key: str) -> None:
        self.failures.pop(key, None)


class Security:
    def __init__(self, store: Any, cfg: dict[str, Any]) -> None:
        self.store = store
        self.enabled = cfg.get('enabled', True)
        self.secure = cfg.get('secure_cookie', False)
        self.guest = bool(cfg.get('guest', False))
        self.allow_setup = bool(cfg.get('allow_setup', True))
        self.configured_guest_permissions: list[str] | None = cfg.get('guest_permissions')
        self.ttl = int(cfg.get('session_seconds', 28800))
        self.users = store.scope('_users')
        if not 60 <= self.ttl <= 604800:
            raise ValueError('Invalid session duration')
        self.dummy = password_hash(secrets.token_hex(16))
        self.throttle = Throttle(int(cfg.get('login_attempts', 5)), int(cfg.get('login_window_seconds', 300)))
        self.catalogue: list[str] = []
        self.groups: list[dict[str, Any]] = []
        self.guest_permissions: list[str] = []

    def configure(self, groups: list[dict[str, Any]]) -> None:
        """Register the permission catalogue declared by the enabled modules and resolve guest permissions."""
        self.groups = groups
        self.catalogue = sorted({p for g in groups for p in g['permissions']})
        wanted = self.configured_guest_permissions
        if wanted is None:
            wanted = [p for p in self.catalogue if p.endswith('.read')]
        unknown = [p for p in wanted if p not in self.catalogue]
        if '*' in wanted or unknown:
            raise ValueError(f'Invalid guest_permissions (wildcard or unknown permission): {unknown or wanted}')
        self.guest_permissions = list(wanted)

    def role_permissions(self, role: str) -> list[str]:
        return {'admin': ['*'], 'member': list(self.catalogue), 'guest': [p for p in self.catalogue if p.endswith('.read')]}.get(role, [])

    @property
    def needs_setup(self) -> bool:
        return self.enabled and self.allow_setup and not self.users.items()

    # ---- identity -------------------------------------------------------------------------------------------------
    @staticmethod
    def digest(raw: str) -> str:
        return hashlib.sha256(raw.encode()).hexdigest()

    def principal(self, request: Request) -> dict[str, Any] | None:
        if not self.enabled:
            return {'username': 'local', 'role': 'admin', 'guest': False, 'permissions': ['*']}
        raw = request.cookies.get(COOKIE, '')
        if not raw or len(raw) > 128:
            return None
        with self.store.transaction() as db:
            row = db.execute('SELECT username FROM sessions WHERE token=? AND expires>?', (self.digest(raw), int(time.time()))).fetchone()
        if not row:
            return None
        if row[0] == GUEST_SESSION:
            return {'username': 'guest', 'role': 'guest', 'guest': True, 'permissions': list(self.guest_permissions)} if self.guest else None
        record = self.users.get(row[0])
        if not record or not record.get('active', True):
            return None
        return {'username': row[0], 'role': role_of(record), 'guest': False, 'permissions': record['permissions']}

    def require(self, request: Request, permission: str | None = None) -> dict[str, Any]:
        principal = self.principal(request)
        if not principal:
            raise HTTPException(401, 'Authentication required')
        if permission and '*' not in principal['permissions'] and permission not in principal['permissions']:
            raise HTTPException(403, 'Permission denied')
        return principal

    def require_admin(self, request: Request) -> dict[str, Any]:
        principal = self.require(request)
        if '*' not in principal['permissions']:
            raise HTTPException(403, 'Administrator permission required')
        return principal

    # ---- sessions & audit -----------------------------------------------------------------------------------------
    def revoke_sessions(self, db: Any, username: str, keep: str | None = None) -> None:
        db.execute('DELETE FROM sessions WHERE username=? AND token!=?', (username, keep or ''))

    def start_session(self, username: str, request: Request, payload: dict[str, Any]) -> Response:
        token = secrets.token_urlsafe(32)
        with self.store.transaction() as db:
            db.execute('DELETE FROM sessions WHERE expires<=? OR token=?', (int(time.time()), self.digest(request.cookies.get(COOKIE, ''))))
            db.execute('INSERT INTO sessions VALUES (?,?,?)', (self.digest(token), username, int(time.time()) + self.ttl))
        response = JSONResponse(payload)
        response.set_cookie(COOKIE, token, httponly=True, secure=self.secure, samesite='strict', max_age=self.ttl, path='/')
        return response

    def record(self, action: str, request: Request, actor: str | None = None, target: str | None = None, ok: bool = True) -> None:
        """Append to the audit trail (bounded). Never raises: auditing must not break a request."""
        ip = request.client.host if request.client else None
        try:
            with self.store.transaction() as db:
                db.execute('INSERT INTO audit (ts, actor, action, target, ip, ok) VALUES (?,?,?,?,?,?)', (int(time.time()), actor, action, target, ip, int(ok)))
                db.execute('DELETE FROM audit WHERE id <= (SELECT MAX(id) FROM audit) - ?', (AUDIT_LIMIT,))
        except Exception:  # noqa: BLE001 - auditing must never break the request being audited
            logging.getLogger('ukernel.security').exception('Could not write the audit event %s', action)

    # ---- HTTP -----------------------------------------------------------------------------------------------------
    def install(self, app: FastAPI) -> None:  # noqa: C901, PLR0915 - a route table; each handler stays small
        @app.middleware('http')
        async def security_headers(request: Request, call_next: Any) -> Response:
            # Custom header prevents cross-origin form submissions; no CORS enabled.
            unsafe = request.method not in ('GET', 'HEAD', 'OPTIONS')
            if unsafe and request.url.path.startswith(('/api/', '/kernel/api/')) and request.headers.get('x-ukernel-request') != '1':
                return JSONResponse({'detail': 'Missing request header'}, status_code=403)
            response = await call_next(request)
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['X-Frame-Options'] = 'DENY'
            response.headers['Referrer-Policy'] = 'same-origin'
            response.headers['Content-Security-Policy'] = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                                           "connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            if request.url.path.startswith(('/api/', '/kernel/api/')):
                response.headers['Cache-Control'] = 'no-store'
            return response

        @app.get('/kernel/api/session')
        def session(request: Request) -> dict[str, Any]:
            return {'enabled': self.enabled, 'user': self.principal(request), 'needs_setup': self.needs_setup,
                    'guest_enabled': self.enabled and self.guest}

        @app.post('/kernel/api/login')
        def login(body: Login, request: Request) -> Response:
            key = f'{request.client.host if request.client else "?"}|{body.username.lower()}'
            wait = self.throttle.retry_after(key)
            if wait:
                self.record('login.throttled', request, target=body.username, ok=False)
                raise HTTPException(429, 'Too many failed attempts; try again later', headers={'Retry-After': str(wait)})
            record = self.users.get(body.username)
            valid = verify(body.password, record['password'] if record else self.dummy)
            if not self.enabled or not record or not valid or not record.get('active', True):
                self.throttle.fail(key)
                self.record('login.failed', request, target=body.username, ok=False)
                raise HTTPException(401, 'Invalid credentials')
            self.throttle.clear(key)
            self.record('login', request, actor=body.username)
            return self.start_session(body.username, request, {'username': body.username})

        @app.post('/kernel/api/guest')
        def guest(request: Request) -> Response:
            if not (self.enabled and self.guest):
                raise HTTPException(403, 'Guest access is disabled')
            self.record('login.guest', request, actor='guest')
            return self.start_session(GUEST_SESSION, request, {'username': 'guest'})

        @app.post('/kernel/api/setup')
        def setup(body: Setup, request: Request) -> Response:
            """Create the first administrator. Loopback only, and only while no account exists."""
            if not self.enabled or not self.allow_setup:
                raise HTTPException(403, 'Setup is disabled')
            if (request.client.host if request.client else '') not in LOOPBACK:
                raise HTTPException(403, 'First-run setup is only available from the local machine; use ukernel user-add')
            with self.store.transaction() as db:
                if db.execute("SELECT 1 FROM kv WHERE namespace='_users' LIMIT 1").fetchone():
                    raise HTTPException(409, 'Setup already completed')
                db.execute('INSERT INTO kv VALUES (?,?,?)', ('_users', body.username, json.dumps(account_record(body.password, ['*'], 'admin'))))
            self.record('setup', request, actor=body.username, target=body.username)
            return self.start_session(body.username, request, {'username': body.username})

        @app.post('/kernel/api/logout')
        def logout(request: Request) -> Response:
            principal = self.principal(request)
            with self.store.transaction() as db:
                db.execute('DELETE FROM sessions WHERE token=?', (self.digest(request.cookies.get(COOKIE, '')),))
            if principal and self.enabled:
                self.record('logout', request, actor=principal['username'])
            response = JSONResponse({'ok': True})
            response.delete_cookie(COOKIE, path='/')
            return response

        @app.post('/kernel/api/account/password')
        def change_password(body: PasswordChange, request: Request) -> dict[str, bool]:
            principal = self.require(request)
            if principal['guest'] or not self.enabled:
                raise HTTPException(403, 'This account has no password')
            record = self.users.get(principal['username'])
            if not record or not verify(body.current, record['password']):
                self.record('password.change', request, actor=principal['username'], ok=False)
                raise HTTPException(403, 'Current password is incorrect')
            with self.store.transaction() as db:
                record['password'] = password_hash(body.new)
                db.execute('UPDATE kv SET value=? WHERE namespace=? AND key=?', (json.dumps(record), '_users', principal['username']))
                self.revoke_sessions(db, principal['username'], keep=self.digest(request.cookies.get(COOKIE, '')))
            self.record('password.change', request, actor=principal['username'])
            return {'ok': True}
