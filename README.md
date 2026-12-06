# µKernel — Build software by composition

[![CI](https://github.com/DmHoly/microkernel/actions/workflows/ci.yml/badge.svg)](https://github.com/DmHoly/microkernel/actions/workflows/ci.yml)

A small Python application kernel for assembling business software from reusable, installable modules. FastAPI on the backend, native HTML/CSS/JavaScript on the frontend. No mandatory Node.js toolchain.

> Build the missing business capability, not the entire application again.

## See it run

Same kernel, three assemblies: the empty shell, a data product and a project board. Only `soft.toml` changes: enabled modules and theme.

![Empty kernel, then Lab Analytics, then Team Board](docs/media/composition.gif)

## Examples

Each example is one configuration file in [`examples/`](examples/). Install the catalog once (see [Quick start](#quick-start)), then pick one:

| Example | Modules | Command |
|---|---|---|
| [`empty.toml`](examples/empty.toml) | none: the bare kernel | `ukernel run --config examples/empty.toml` |
| [`analytics.toml`](examples/analytics.toml) | `data` + leaves `ml`, `report` | `ukernel run --config examples/analytics.toml` |
| [`board.toml`](examples/board.toml) | `projects` + leaf `kanban` | `ukernel run --config examples/board.toml` |
| [`soft.toml`](examples/soft.toml) | the full catalog | `ukernel run --config examples/soft.toml` |
| [`secure.toml`](examples/secure.toml) | the full catalog with authentication enabled | `ukernel user-add admin --permission "*" --config examples/secure.toml`, then `ukernel run --config examples/secure.toml` |

### Lab Analytics: one dataset, several leaves

The `data` branch owns the dataset and publishes it as the `data.query` capability. The regression and reporting leaves consume it through the service registry, without importing each other. Edit the data, save, and both leaves follow. The theme switch is a core feature, no plugin code involved.

![Editing the dataset, then regression and reporting, then dark theme](docs/media/analytics.gif)

### Team Board: a leaf on top of a branch

Tasks are created in the `projects` branch. The `kanban` leaf renders the same tasks through the `projects.tasks` and `projects.move` capabilities.

![Creating tasks in Projects, then moving them across the Kanban board](docs/media/board.gif)

## Software development layer

µKernel is a layer above web frameworks, not a replacement for them. The unit of reuse is a business capability with its API, services, utilities and optional UI. A software product is a configured assembly of these capabilities.

```mermaid
graph TD
  S[Soft: product configuration and theme] --> C[Core: FastAPI kernel and UI shell]
  C --> D[Branch: Data]
  D --> R[Leaf: Reporting]
  D --> M[Leaf: Machine learning]
  C --> P[Branch: Project management - future]
```

| Layer | Responsibility |
|---|---|
| Soft | Product name, selected packages and visual identity |
| Core | Discovery, dependency resolution, lifecycle, service registry, API and UI shell |
| Branch | Business context; may expose services, UI and child modules |
| Leaf | Business extension; requires a valid parent branch |

Branches may also contain branches. The module tree controls ownership and navigation; the capability dependency graph controls initialization. A leaf is not standalone: it is portable only to a compatible context.

## Quick start

Python 3.11+. From the repository root:

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]' -e plugins/data -e plugins/report -e plugins/ml -e plugins/projects -e plugins/kanban
ukernel run --config examples/soft.toml
```

Open http://127.0.0.1:8000 (API documentation: `/docs`). On Windows activate with `.venv\Scripts\activate`.

To start a new product:

```sh
ukernel init my-product
cd my-product
# Edit soft.toml to select installed modules and theme.
ukernel user-add admin --permission "*"
ukernel run
```

Installing a package makes it discoverable; enabling it in `soft.toml` makes it part of the application. This separation is intentional. Restart after changing composition.

## Plugin catalog

| Package (local install path) | ID | Kind | Status |
|---|---|---|---|
| `plugins/data` | `data` | Branch | Editable persistent dataset and query capability |
| `plugins/report` | `report` | Leaf of data | Summary report |
| `plugins/ml` | `ml` | Leaf of data | Ordinary least squares regression |
| `plugins/projects` | `projects` | Branch | Persistent task management |
| `plugins/kanban` | `kanban` | Leaf of projects | Task workflow board |
| Future: PCA / classification | — | Leaves of data | Planned |

Each package has its own `pyproject.toml` and can be installed into the same virtual environment as the kernel. These packages are not published to PyPI.

## Build a module

```python
from ukernel import Module

def setup(ctx):
    query = ctx.require('data.query')
    @ctx.router.get('/count')
    def count():
        return {'count': len(query())}

def module():
    return Module('count', 'Count', 'leaf', 'data',
                  requires=('data.query',), setup=setup)
```

Declare the factory in the plugin package's `pyproject.toml`:

```toml
[project.entry-points."ukernel.modules"]
count = "my_count:module"
```

For UI, set `assets=Path(__file__).parent / 'static'`, include static files as package data, and provide `static/app.js`:

```javascript
export async function mount(root, ui) {
  const data = await ui.api('count');
  root.append(ui.element('h1', `Rows: ${data.count}`));
  return () => { /* remove listeners or timers */ };
}
```

The module owns its content, not the application shell. Its API lives under `/api/<module-id>/` and assets under `/modules/<module-id>/`. Python service contracts can be reused without HTTP inside the process. Async startup/shutdown hooks are optional; setup is synchronous.

## Visual consistency

The product supplies design tokens, the core owns the navigation and page shell, branches may supply reusable business UI components, and leaves render content. Modules should use the shared CSS classes and variables, scope custom CSS to their mount root, and return a cleanup function when necessary.

```toml
[soft]
name = "Data Studio"
[plugins]
enabled = ["data", "report", "ml"]
[theme]
primary = "#176c70"
background = "#f1f5f5"
radius = "12px"
```

The SDK provides native DOM helpers, cards, notifications, cancellation and a namespaced API client. A React/Vue/Angular adapter can implement the same `mount(root, ui)` contract with compiled assets; adapters are not included yet. A shared Web Components library is a future extension, not a requirement for using the core.

## Development and quality

```sh
pytest -q
```

Continuous integration ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every push to `main` and on every pull request. It installs the core and all catalog plugins in editable mode on Python 3.11 and 3.12, then runs `python -m pytest -q`.

Development workflow: define the product configuration, install available branches/leaves, identify missing capabilities, implement the smallest new module, test its contract, then reuse it in future products.


## v0.2 — application foundation

This version adds persistent module storage, local authentication, inherited permissions, event dispatch, lifecycle hooks, SDK major validation, CLI scaffolding, and a second independent business branch. See [SDK reference](docs/PLUGIN-SDK.md) and [deployment notes](docs/DEPLOYMENT.md).

### Install the full catalog

```sh
python -m pip install -e '.[dev]' -e plugins/data -e plugins/report -e plugins/ml -e plugins/projects -e plugins/kanban
ukernel modules
ukernel check --config examples/soft.toml
ukernel run --config examples/soft.toml
```

The local demo allows editing a shared dataset, generating a summary, fitting linear regression, creating tasks, and moving tasks through Kanban. State survives restarts. Data and Projects are independent branches; Reporting and ML require Data; Kanban requires Projects. All use the same shell and theme.

### Secure local workspace

```sh
ukernel user-add admin --permission '*' --config examples/secure.toml
ukernel user-add analyst --permission data.read --config examples/secure.toml
ukernel run --config examples/secure.toml
```

Write permissions are `data.write` and `projects.write`; read permissions are `data.read` and `projects.read`. An administrator has `*`. The demo profile explicitly disables authentication and must remain local.

### Develop only the missing brick

```sh
ukernel new-plugin statistics --parent data
pip install -e plugins/statistics
# Add statistics to [plugins].enabled in soft.toml, then restart.
```

The generated package contains an entry point, FastAPI route and native JavaScript view. It is an independent distribution. The core is not modified when the product adds a plugin.

### Scope

A complete starter foundation for trusted, single-process local/internal applications, not a fully hardened enterprise platform. Production deployment requires TLS, login rate limiting, backup policy, security review, browser verification and deployment-specific monitoring. No SSO, tenant isolation, distributed events, relational ORM/migration framework, hot installation, third-party plugin sandbox or automated vulnerability certification. SQLite is the reference persistence implementation. Packages remain unpublished on PyPI.
