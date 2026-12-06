# Plugin SDK v1

Install packages in the application's virtual environment, then explicitly enable IDs in the product TOML. Only trusted packages should be installed. The kernel is not a sandbox.

## Module contract

`Module(id, title, kind, parent, requires, provides, assets, setup, startup, shutdown, version, sdk_version, permission, icon)`. `icon` is an optional name from the shell's icon set (see [design system](DESIGN-SYSTEM.md)); it defaults to `folder` for a branch and `box` for a leaf.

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

Package static assets including `app.js`, export `mount(root, ui)`; optionally return a synchronous cleanup function. `ui.api(path, options)` sends same-origin JSON requests with session credentials and request header; `ui.signal` cancels fetches when navigation changes. Primitives and components: `ui.element(tag, text, class)`, `ui.icon(name)`, `ui.badge(text, tone, icon)`, `ui.button(label, {iconName, variant, small, submit, onClick, aria})` (a button is `type="button"` unless `submit: true`), `ui.card(title)`, `ui.pageHeader({title, description, actions})`, `ui.stat({label, value, detail, tone})`, `ui.table(columns, rows)`, `ui.tabs(items, onChange)`, `ui.emptyState({title, text, action, iconName})`, `ui.notify(message, 'success' | 'danger')`, `ui.notice(text, {tone, iconName})`, `ui.field(label, control, help)` and `ui.dialog({title, content, actions, onClose})` (a native modal `<dialog>`: focus trap and Escape come from the browser). All DOM content from external sources must be rendered as text, not raw HTML (these helpers use `textContent`).

A branch may publish business components as ES modules under its own assets, for example `/modules/data/components/chart.js` (`scatterChart`, `barChart`, `sparkline`). Its leaves may import them: a branch's published components are part of its public contract, so keep them backward compatible. Use `.card`, `.grid`, `.muted`, `.row`, `.badge`, `.table-wrap` and native forms. Use only the semantic tokens (`--primary`, `--surface`, `--surface-2`, `--text`, `--muted`, `--border`, `--success`/`--warning`/`--danger`/`--info`, `--series-1..8`, `--radius`, `--space-*`, …) and never raw colors; the Soft sets `--brand`, `--brand-dark`, `--radius`, `--font` through `[theme]`. Scope custom CSS to `[data-module="your_id"]` and remove injected `<style>` elements in the cleanup function. Light and dark themes are switched by the shell; tokens adapt automatically. A compiled React/Vue/Angular plugin can export the same mount contract and unmount its framework root on cleanup. These framework adapters are not included or tested. No external CDN scripts under default CSP.

Scaffolding: `ukernel init <dir> [--dev]` writes `soft.toml` (`--dev` disables authentication for local work), and `ukernel new-plugin <id> [--parent <branch>]` writes an installable plugin with a route and a view built on the components above. `ukernel check` validates the composition and the theme's contrast.

## Permissions

Declare every permission a module checks: `Module(..., permissions=('notes.read', 'notes.write'))` and guard routes with `Depends(ctx.permission('notes.write'))`. Declared permissions populate the catalogue shown in Administration → Accounts, so an administrator can grant them one by one or through a role (`admin` = everything, `member` = every catalogue permission, `guest` = the `*.read` permissions). Using a permission that is not declared logs a warning, because nobody could grant it from the UI. Give the module an `icon` (a name from the shell sprite, such as `database`, `folder`, `chart`) to choose its navigation icon.

## Release checklist

Run tests for missing parents, missing capabilities, permission inheritance, service behavior, persistence, lifecycle and browser integration. Build a wheel and verify static files are included. Pin package versions in the consuming product's environment. Restart when the enabled modules change; no live plugin installation/uninstallation.
