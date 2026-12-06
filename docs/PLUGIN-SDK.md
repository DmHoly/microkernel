# Plugin SDK v1

Install packages in the application's virtual environment, then explicitly enable IDs in the product TOML. Only trusted packages should be installed. The kernel is not a sandbox.

## Module contract

`Module(id, title, kind, parent, requires, provides, assets, setup, startup, shutdown, version, sdk_version, permission)`.

- IDs are lowercase and unique; a leaf requires an enabled parent branch. Branches may be nested.
- `requires` and `provides` describe named service contracts; declare breaking changes using a new capability name (e.g. `data.query.v2`). Only SDK major 1 is supported. Package dependencies use standard Python version ranges.
- `setup(ctx)` is synchronous, registers routes and services. It runs in dependency order. A provided capability must be registered before setup returns. Do not start background resources in setup.
- `startup(ctx)` and `shutdown(ctx)` may be sync or async; shutdown runs in reverse order for successfully started modules.
- `ctx.router` is a FastAPI router under `/api/<id>`; authentication and inherited module permissions apply automatically. Add `Depends(ctx.permission('domain.write'))` for mutations.
- `ctx.store.get/set/update/delete` stores JSON per module in SQLite; `update(key, fn, default)` is atomic. Keep callbacks short and never recursively access the database from them. Use a separate ORM for relational or large datasets.
- `ctx.events.subscribe(topic, callback)` returns an unsubscribe function; `emit(topic, payload)` is synchronous and in-process. No durability or delivery across workers. Subscribers may fail; do not assume event delivery and database writes form one transaction.
- `ctx.config` contains the module's `[module.<id>]` table. Do not put secrets in `[soft]` or `[theme]`: those are returned to clients.
- `ctx.require` returns trusted in-process services, not an authorization boundary. A plugin consuming a protected service must enforce the appropriate permissions on its own exposed endpoints.

## Frontend contract

Package static assets including `app.js`, export `mount(root, ui)`; optionally return a synchronous cleanup function. `ui.api(path, options)` sends same-origin JSON requests with session credentials and request header; `ui.signal` cancels fetches when navigation changes. `ui.element`, `ui.card`, `ui.notify` provide common primitives. All DOM content from external sources must be rendered as text, not raw HTML.

Use `.card`, `.grid`, `.muted`, `.toolbar`, and native forms/buttons/tables. Theme variables: `--primary`, `--background`, `--surface`, `--text`, `--muted`, `--border`, `--radius`, `--font`, `--space`. Scope custom CSS to `[data-module="your_id"]`. Dark mode overrides surface/text tokens. A compiled React/Vue/Angular plugin can export the same mount contract and unmount its framework root on cleanup. These framework adapters are not included or tested. No external CDN scripts under default CSP.

## Release checklist

Run tests for missing parents, missing capabilities, permission inheritance, service behavior, persistence, lifecycle and browser integration. Build a wheel and verify static files are included. Pin package versions in the consuming product's environment. Restart when the enabled modules change; no live plugin installation/uninstallation.
