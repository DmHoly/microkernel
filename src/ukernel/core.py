import inspect
import logging
import re
import time
import tomllib
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import admin
from .events import EventBus
from .security import Security
from .storage import Store


@dataclass(frozen=True)
class Module:
    id: str
    title: str
    kind: str = 'branch'
    parent: str | None = None
    requires: tuple[str, ...] = ()
    provides: tuple[str, ...] = ()
    assets: Path | None = None
    setup: object = None
    startup: object = None
    shutdown: object = None
    version: str = "1.0.0"
    sdk_version: int = 1
    permission: str | None = None
    icon: str = ''
    permissions: tuple[str, ...] = ()

@dataclass
class Context:
    module: Module
    router: APIRouter
    _services: dict = field(repr=False)
    store: object = None
    events: object = None
    config: dict = field(default_factory=dict)
    security: Security = None  # type: ignore[assignment]
    def permission(self, name):
        if name != self.module.permission and name not in self.module.permissions:
            logging.warning('Module %s uses permission %s that it does not declare; administrators cannot grant it from the accounts page', self.module.id, name)
        def check(request: Request): return self.security.require(request, name)
        return check
    def provide(self, name, value):
        if name not in self.module.provides or name in self._services:
            raise ValueError(f'Undeclared or duplicate service: {name}')
        self._services[name] = value
    def require(self, name):
        if name not in self.module.requires:
            raise ValueError(f'Undeclared dependency: {name}')
        return self._services[name]

def _index(modules):
    """Validate each module on its own and index them by id and by provided capability."""
    by_id, providers = {}, {}
    for m in modules:
        if not re.fullmatch(r'[a-z][a-z0-9_-]*', m.id) or m.id in by_id:
            raise ValueError(f'Invalid or duplicate module: {m.id}')
        if m.kind not in ('branch', 'leaf') or (m.kind == 'leaf' and not m.parent):
            raise ValueError(f'Invalid module kind/parent: {m.id}')
        if m.sdk_version != 1: raise ValueError(f"Unsupported SDK version: {m.id}")
        by_id[m.id] = m
        for name in m.provides:
            if name in providers: raise ValueError(f'Duplicate capability: {name}')
            providers[name] = m.id
    return by_id, providers

def _dependencies(modules, by_id, providers):
    deps = {}
    for m in modules:
        if m.parent and (m.parent not in by_id or by_id[m.parent].kind != 'branch'):
            raise ValueError(f'Missing or invalid parent: {m.id}')
        missing = set(m.requires) - providers.keys()
        if missing: raise ValueError(f'{m.id}: missing capabilities {missing}')
        deps[m.id] = {providers[n] for n in m.requires} | ({m.parent} if m.parent else set())
    return deps

def resolve(modules):
    by_id, providers = _index(modules)
    deps = _dependencies(modules, by_id, providers)
    ordered = []
    while deps:
        ready = sorted(k for k,v in deps.items() if not v)
        if not ready: raise ValueError(f'Dependency cycle: {deps}')
        for k in ready:
            ordered.append(by_id[k]); del deps[k]
        for v in deps.values(): v.difference_update(ready)
    return ordered

def discover(enabled):
    """Load the enabled modules from installed entry points. Returns (modules, {id: 'dist version'})."""
    if len(set(enabled)) != len(enabled): raise ValueError('Duplicate enabled plugin')
    found, sources = {}, {}
    for ep in entry_points(group='ukernel.modules'):
        if ep.name not in enabled: continue
        if ep.name in found: raise ValueError(f'Duplicate entry point: {ep.name}')
        mod = ep.load()()
        if mod.id != ep.name: raise ValueError('Entry point ID mismatch')
        found[ep.name] = mod
        if ep.dist: sources[ep.name] = f'{ep.dist.name} {ep.dist.version}'
    if set(enabled) - found.keys(): raise ValueError(f'Missing packages: {set(enabled)-found.keys()}')
    return list(found.values()), sources

def _lifespan(contexts):
    async def invoke(fn, ctx):
        result = fn(ctx)
        if inspect.isawaitable(result): await result
    @asynccontextmanager
    async def lifespan(app):
        started = []
        try:
            for m, ctx in contexts:
                if m.startup: await invoke(m.startup, ctx)
                started.append((m, ctx))
            yield
        finally:
            for m, ctx in reversed(started):
                if m.shutdown:
                    try: await invoke(m.shutdown, ctx)
                    except Exception: logging.exception("Shutdown failed: %s", m.id)
    return lifespan

def _mount_modules(app, ordered, cfg, store, security):
    """Create each module's router, run its setup, and mount its API and static assets. Returns (module, context) pairs."""
    services, contexts, permission_tree, events = {}, [], {}, EventBus()
    def guard(permissions):
        def check(request: Request):
            security.require(request)
            for permission in permissions: security.require(request, permission)
        return check
    for m in ordered:
        permissions = permission_tree.get(m.parent, ()) + ((m.permission,) if m.permission else ())
        permission_tree[m.id] = permissions
        router = APIRouter(prefix=f'/api/{m.id}', dependencies=[Depends(guard(permissions))])
        ctx = Context(m, router, services, store.scope(m.id), events, cfg.get('module', {}).get(m.id, {}), security)
        if m.setup: m.setup(ctx)
        if set(m.provides) - services.keys(): raise ValueError(f'{m.id}: missing service registration')
        app.include_router(router)
        if m.assets: app.mount(f'/modules/{m.id}', StaticFiles(directory=m.assets), name=f'module-{m.id}')
        contexts.append((m, ctx))
    return contexts

def _install_shell(app, ordered, cfg, shell_cfg, security):
    static = Path(__file__).parent / 'static'
    app.mount('/kernel/static', StaticFiles(directory=static), name='kernel-static')
    @app.get('/', include_in_schema=False)
    def home(): return FileResponse(static/'index.html')
    @app.get('/kernel/api/public')
    def public_view(): return {'soft':cfg.get('soft',{}), 'theme':cfg.get('theme',{}), 'shell':shell_cfg}
    @app.get('/kernel/api/config')
    def config_view(request: Request):
        principal=security.require(request)
        visible={m.id for m in ordered if not m.permission or '*' in principal['permissions'] or m.permission in principal['permissions']}
        for m in ordered:
            if m.parent and m.parent not in visible: visible.discard(m.id)
        return {'soft':cfg.get('soft',{}), 'theme':cfg.get('theme',{}), 'shell':shell_cfg, 'modules':[{'id':m.id,'title':m.title,'kind':m.kind,'parent':m.parent,'ui':bool(m.assets),'version':m.version,'icon':m.icon} for m in ordered if m.id in visible]}
    @app.get('/healthz')
    def health(): return {'status':'ok'}

def create_app(config='soft.toml', *, modules=None):
    with open(config,'rb') as f: cfg = tomllib.load(f)
    sources = {}
    if modules is None: modules, sources = discover(cfg.get('plugins',{}).get('enabled',[]))
    ordered = resolve(modules)
    shell_cfg = cfg.get('shell', {})
    if shell_cfg.get('navigation', 'sidebar') not in ('sidebar', 'header'): raise ValueError("[shell] navigation must be 'sidebar' or 'header'")
    db_path = Path(cfg.get("storage",{}).get("path",".ukernel/state.sqlite3"))
    if not db_path.is_absolute(): db_path=Path(config).resolve().parent/db_path
    store=Store(db_path); security=Security(store,cfg.get("auth",{}))
    security.configure([{'id':m.id,'title':m.title,'permissions':sorted({p for p in (m.permission,*m.permissions) if p})} for m in ordered if m.permission or m.permissions])
    contexts = []
    app = FastAPI(title=cfg.get('soft',{}).get('name','µKernel'), lifespan=_lifespan(contexts))
    security.install(app)
    admin.install(app, security, ordered, sources, time.time())
    app.state.store=store
    app.state.modules=ordered
    _install_shell(app, ordered, cfg, shell_cfg, security)
    contexts.extend(_mount_modules(app, ordered, cfg, store, security))
    return app
