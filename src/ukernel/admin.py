"""Administration API: accounts, roles, permission catalogue, system overview, modules, security events.

Every endpoint requires an administrator (permission `*`). When authentication is disabled the local user is an
administrator, so the panel works for preparing accounts; nothing is enforced until `[auth] enabled = true`.
"""
from __future__ import annotations

import json
import platform
import time
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from .security import MAX_PASSWORD, MIN_PASSWORD, USERNAME_PATTERN, Security, account_record, password_hash, role_of

Role = Literal['admin', 'member', 'guest', 'custom']


class NewAccount(BaseModel):
    username: str = Field(pattern=USERNAME_PATTERN)
    password: str = Field(min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)
    role: Role = 'member'
    permissions: list[str] | None = None


class AccountPatch(BaseModel):
    role: Role | None = None
    permissions: list[str] | None = None
    active: bool | None = None
    password: str | None = Field(default=None, min_length=MIN_PASSWORD, max_length=MAX_PASSWORD)


def _load(db: Any) -> dict[str, dict[str, Any]]:
    return {k: json.loads(v) for k, v in db.execute("SELECT key, value FROM kv WHERE namespace='_users'")}


def _save(db: Any, name: str, record: dict[str, Any]) -> None:
    db.execute('INSERT INTO kv VALUES (?,?,?) ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value', ('_users', name, json.dumps(record)))


def _admins(users: dict[str, dict[str, Any]]) -> list[str]:
    return [name for name, record in users.items() if '*' in record['permissions'] and record.get('active', True)]


def _view(name: str, record: dict[str, Any]) -> dict[str, Any]:
    return {'username': name, 'role': role_of(record), 'permissions': record['permissions'],
            'active': record.get('active', True), 'created': record.get('created')}


def _permissions_for(security: Security, role: str, requested: list[str] | None) -> list[str]:
    if role == 'admin':
        return ['*']
    permissions = security.role_permissions(role) if requested is None else sorted(set(requested))
    unknown = [p for p in permissions if p not in security.catalogue]
    if unknown:  # also rejects '*' for non-admin roles
        raise HTTPException(422, f'Unknown permissions: {", ".join(unknown)}')
    return permissions


def install(app: FastAPI, security: Security, modules: list[Any], module_sources: dict[str, str], started: float) -> None:  # noqa: C901, PLR0915 - a route table; each handler stays small
    store = security.store

    @app.get('/kernel/api/admin/permissions')
    def permissions(request: Request) -> dict[str, Any]:
        security.require_admin(request)
        return {'groups': security.groups,
                'roles': {role: security.role_permissions(role) for role in ('admin', 'member', 'guest')},
                'guest': {'enabled': security.guest, 'permissions': security.guest_permissions}}

    @app.get('/kernel/api/admin/accounts')
    def list_accounts(request: Request) -> list[dict[str, Any]]:
        security.require_admin(request)
        return [_view(name, record) for name, record in sorted(security.users.items().items())]

    @app.post('/kernel/api/admin/accounts', status_code=201)
    def create_account(body: NewAccount, request: Request) -> dict[str, Any]:
        actor = security.require_admin(request)['username']
        record = account_record(body.password, _permissions_for(security, body.role, body.permissions), body.role)
        with store.transaction() as db:
            if body.username in _load(db):
                raise HTTPException(409, 'Account already exists')
            _save(db, body.username, record)
        security.record('account.create', request, actor=actor, target=body.username)
        return _view(body.username, record)

    @app.patch('/kernel/api/admin/accounts/{username}')
    def update_account(username: str, body: AccountPatch, request: Request) -> dict[str, Any]:
        actor = security.require_admin(request)['username']
        with store.transaction() as db:
            users = _load(db)
            record = users.get(username)
            if record is None:
                raise HTTPException(404, 'Account not found')
            had_admin = bool(_admins(users))
            if body.role is not None or body.permissions is not None:
                role = body.role or role_of(record)
                if body.role is not None and body.role != 'custom' and body.permissions is None:
                    record['permissions'] = _permissions_for(security, role, None)
                else:
                    record['permissions'] = _permissions_for(security, role, body.permissions if body.permissions is not None else record['permissions'])
                record['role'] = role
            if body.active is not None:
                if username == actor and not body.active:
                    raise HTTPException(409, 'You cannot deactivate your own account')
                record['active'] = body.active
            if body.password is not None:
                record['password'] = password_hash(body.password)
            if had_admin and not _admins(users):
                raise HTTPException(409, 'At least one active administrator is required')
            _save(db, username, record)
            if body.password is not None or body.active is False:
                security.revoke_sessions(db, username)
        security.record('account.update', request, actor=actor, target=username)
        return _view(username, record)

    @app.delete('/kernel/api/admin/accounts/{username}')
    def delete_account(username: str, request: Request) -> dict[str, bool]:
        actor = security.require_admin(request)['username']
        if username == actor:
            raise HTTPException(409, 'You cannot delete your own account')
        with store.transaction() as db:
            users = _load(db)
            if username not in users:
                raise HTTPException(404, 'Account not found')
            had_admin = bool(_admins(users))
            del users[username]
            if had_admin and not _admins(users):
                raise HTTPException(409, 'At least one active administrator is required')
            db.execute("DELETE FROM kv WHERE namespace='_users' AND key=?", (username,))
            security.revoke_sessions(db, username)
        security.record('account.delete', request, actor=actor, target=username)
        return {'ok': True}

    @app.get('/kernel/api/admin/overview')
    def overview(request: Request) -> dict[str, Any]:
        security.require_admin(request)
        users = security.users.items()
        now = int(time.time())
        with store.transaction() as db:
            sessions = db.execute('SELECT COUNT(*) FROM sessions WHERE expires>?', (now,)).fetchone()[0]
            counts = dict(db.execute('SELECT action, COUNT(*) FROM audit WHERE ts>? AND action IN (?,?,?) GROUP BY action',
                                     (now - 86400, 'login', 'login.failed', 'login.throttled')).fetchall())
        try:
            kernel_version = version('ukernel')
        except PackageNotFoundError:
            kernel_version = 'unknown'
        return {
            'version': kernel_version, 'python': platform.python_version(), 'uptime_seconds': int(time.time() - started),
            'auth': {'enabled': security.enabled, 'guest': security.guest, 'setup_open': security.needs_setup},
            'storage': {'path': str(store.path), 'bytes': Path(store.path).stat().st_size if Path(store.path).exists() else 0},
            'accounts': {'total': len(users), 'active': sum(1 for r in users.values() if r.get('active', True)),
                         'admins': len(_admins(users))},
            'sessions': sessions, 'modules': len(modules),
            'last_24h': {'logins': counts.get('login', 0), 'failed': counts.get('login.failed', 0) + counts.get('login.throttled', 0)},
        }

    @app.get('/kernel/api/admin/modules')
    def module_inventory(request: Request) -> list[dict[str, Any]]:
        security.require_admin(request)
        return [{'id': m.id, 'title': m.title, 'kind': m.kind, 'parent': m.parent, 'version': m.version, 'icon': m.icon,
                 'provides': list(m.provides), 'requires': list(m.requires),
                 'permissions': sorted({p for p in (m.permission, *m.permissions) if p}), 'ui': bool(m.assets),
                 'package': module_sources.get(m.id)} for m in modules]

    @app.get('/kernel/api/admin/events')
    def events(request: Request, limit: int = 100) -> list[dict[str, Any]]:
        security.require_admin(request)
        with store.transaction() as db:
            rows = db.execute('SELECT id, ts, actor, action, target, ip, ok FROM audit ORDER BY id DESC LIMIT ?', (max(1, min(limit, 500)),)).fetchall()
        return [{'id': r[0], 'ts': r[1], 'actor': r[2], 'action': r[3], 'target': r[4], 'ip': r[5], 'ok': bool(r[6])} for r in rows]
