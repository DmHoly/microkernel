from dataclasses import dataclass, field
from pathlib import Path
from importlib.metadata import entry_points
from contextlib import asynccontextmanager
import re
import tomllib
import inspect
import logging
from fastapi import Depends, Request
from .storage import Store
from .security import Security
from .events import EventBus
from fastapi import FastAPI, APIRouter
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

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

@dataclass
class Context:
    module: Module
    router: APIRouter
    _services: dict = field(repr=False)
    store: object = None
    events: object = None
    config: dict = field(default_factory=dict)
    security: object = None
    def permission(self, name):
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

def resolve(modules):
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
    deps = {}
    for m in modules:
        if m.parent and (m.parent not in by_id or by_id[m.parent].kind != 'branch'):
            raise ValueError(f'Missing or invalid parent: {m.id}')
        missing = set(m.requires) - providers.keys()
        if missing: raise ValueError(f'{m.id}: missing capabilities {missing}')
        deps[m.id] = {providers[n] for n in m.requires} | ({m.parent} if m.parent else set())
    ordered = []
    while deps:
        ready = sorted(k for k,v in deps.items() if not v)
        if not ready: raise ValueError(f'Dependency cycle: {deps}')
        for k in ready:
            ordered.append(by_id[k]); del deps[k]
        for v in deps.values(): v.difference_update(ready)
    return ordered

def create_app(config='soft.toml', *, modules=None):
    with open(config,'rb') as f: cfg = tomllib.load(f)
    enabled = cfg.get('plugins',{}).get('enabled',[])
    if len(set(enabled)) != len(enabled): raise ValueError('Duplicate enabled plugin')
    if modules is None:
        discovered = {}
        for ep in entry_points(group='ukernel.modules'):
            if ep.name not in enabled: continue
            if ep.name in discovered: raise ValueError(f'Duplicate entry point: {ep.name}')
            mod = ep.load()()
            if mod.id != ep.name: raise ValueError('Entry point ID mismatch')
            discovered[ep.name] = mod
        if set(enabled) - discovered.keys(): raise ValueError(f'Missing packages: {set(enabled)-discovered.keys()}')
        modules = list(discovered.values())
    ordered = resolve(modules)
    db_path = Path(cfg.get("storage",{}).get("path",".ukernel/state.sqlite3"))
    if not db_path.is_absolute(): db_path=Path(config).resolve().parent/db_path
    store=Store(db_path); security=Security(store,cfg.get("auth",{})); events=EventBus()
    services, contexts = {}, []
    async def invoke(fn, ctx):
        result=fn(ctx)
        if inspect.isawaitable(result): await result
    @asynccontextmanager
    async def lifespan(app):
        started = []
        try:
            for m,ctx in contexts:
                if m.startup: await invoke(m.startup,ctx)
                started.append((m,ctx))
            yield
        finally:
            for m,ctx in reversed(started):
                if m.shutdown:
                    try: await invoke(m.shutdown,ctx)
                    except Exception: logging.exception("Shutdown failed: %s",m.id)
    app = FastAPI(title=cfg.get('soft',{}).get('name','µKernel'), lifespan=lifespan)
    security.install(app)
    app.state.store=store
    app.state.modules=ordered
    static = Path(__file__).parent / 'static'
    app.mount('/kernel/static', StaticFiles(directory=static), name='kernel-static')
    @app.get('/', include_in_schema=False)
    def home(): return FileResponse(static/'index.html')
    @app.get('/kernel/api/config')
    def config_view(request: Request):
        principal=security.require(request)
        visible={m.id for m in ordered if not m.permission or '*' in principal['permissions'] or m.permission in principal['permissions']}
        for m in ordered:
            if m.parent and m.parent not in visible: visible.discard(m.id)
        return {'soft':cfg.get('soft',{}), 'theme':cfg.get('theme',{}), 'modules':[{'id':m.id,'title':m.title,'kind':m.kind,'parent':m.parent,'ui':bool(m.assets),'version':m.version,'icon':m.icon} for m in ordered if m.id in visible]}
    @app.get('/healthz')
    def health(): return {'status':'ok'}
    def guard(permissions):
        def check(request: Request):
            security.require(request)
            for permission in permissions: security.require(request,permission)
        return check
    permission_tree={}
    for m in ordered:
        permissions=permission_tree.get(m.parent,())+((m.permission,) if m.permission else ())
        permission_tree[m.id]=permissions
        router = APIRouter(prefix=f'/api/{m.id}',dependencies=[Depends(guard(permissions))])
        ctx = Context(m, router, services, store.scope(m.id), events, cfg.get('module',{}).get(m.id,{}), security)
        if m.setup: m.setup(ctx)
        if set(m.provides)-services.keys(): raise ValueError(f'{m.id}: missing service registration')
        app.include_router(router)
        if m.assets: app.mount(f'/modules/{m.id}', StaticFiles(directory=m.assets),name=f'module-{m.id}')
        contexts.append((m,ctx))
    return app
