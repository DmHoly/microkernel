# µKernel — Build software by composition

[![CI](https://github.com/DmHoly/microkernel/actions/workflows/ci.yml/badge.svg)](https://github.com/DmHoly/microkernel/actions/workflows/ci.yml)

A small Python application kernel for assembling business software from reusable, installable modules. FastAPI on the backend, native HTML/CSS/JavaScript on the frontend, one design system for every module. No mandatory Node.js toolchain.

> Build the missing business capability, not the entire application again.

![The same kernel as a data lab (light) and as a team board (dark)](docs/media/hero.png)

## Quickstart: build your own app

µKernel is a **dependency**, not a template to fork. Your application repository holds only what is yours: a `soft.toml` and your plugins.

```text
my-app/
├── soft.toml          # product name, theme, enabled modules
├── requirements.txt   # ukernel + your plugins (+ any catalog plugin you reuse)
└── plugins/
    ├── inventory/     # a branch you wrote
    └── stock/         # a leaf of that branch
```

```sh
mkdir my-app && cd my-app
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install "ukernel @ git+https://github.com/DmHoly/microkernel.git"

ukernel init . --dev                            # writes soft.toml (authentication off: local only)
ukernel new-plugin inventory                    # a branch
ukernel new-plugin stock --parent inventory     # a leaf of it
pip install -e plugins/inventory -e plugins/stock
```

Enable them in `soft.toml`, check the composition, run:

```toml
[plugins]
enabled = ["inventory", "stock"]
```

```sh
ukernel check      # fails before startup on a missing parent or capability, a cycle, or a brand color with too little contrast
ukernel run        # http://127.0.0.1:8000  (API documentation: /docs)
```

![The generated starter plugins in the shared shell](docs/media/quickstart.png)

You now own two packages, each with a manifest, a FastAPI route and a native JavaScript view. Edit `plugins/stock/src/uk_stock/__init__.py` (backend) and `.../static/app.js` (UI). The kernel, shell, navigation, theme, dark mode and components come from the dependency, so a kernel update never touches your code.

To make the install reproducible, commit a `requirements.txt` and pin the kernel to a tag or commit once you rely on it (`...microkernel.git@<tag-or-commit>`):

```text
ukernel @ git+https://github.com/DmHoly/microkernel.git
-e plugins/inventory
-e plugins/stock
```

To reuse a plugin of this repository's catalog (they are not on PyPI), install it from its subdirectory and add its ID to `enabled`:

```sh
pip install "ukernel-data @ git+https://github.com/DmHoly/microkernel.git#subdirectory=plugins/data"
```

Installing a package makes it discoverable; enabling it in `soft.toml` makes it part of the application. Restart after changing composition.

## See it run

Same kernel, three assemblies: the empty shell, a data product and a project board. Only `soft.toml` changes: enabled modules, brand color, radius.

![Empty kernel, then Lab Analytics, then Team Board](docs/media/composition.gif)

## Examples

Each example is one configuration file in [`examples/`](examples/). To try them, clone this repository and install the catalog (see [Run the catalog from this repository](#run-the-catalog-from-this-repository)), then pick one:

| Example | Modules | Command |
|---|---|---|
| [`empty.toml`](examples/empty.toml) | none: the bare kernel | `ukernel run --config examples/empty.toml` |
| [`analytics.toml`](examples/analytics.toml) | `data` + leaves `ml`, `report` | `ukernel run --config examples/analytics.toml` |
| [`board.toml`](examples/board.toml) | `projects` + leaf `kanban`, with demo tasks | `ukernel run --config examples/board.toml` |
| [`soft.toml`](examples/soft.toml) | the full catalog | `ukernel run --config examples/soft.toml` |
| [`secure.toml`](examples/secure.toml) | the full catalog with authentication enabled | `ukernel user-add admin --permission "*" --config examples/secure.toml`, then `ukernel run --config examples/secure.toml` |

State is stored in a SQLite file next to the configuration file (`.ukernel/`, ignored by git).

### Lab Analytics: one dataset, several leaves

The `data` branch owns the dataset and publishes it as the `data.query` capability. The regression and reporting leaves consume it through the service registry, without importing each other, and draw with the branch's chart components. Add a row, save, and both leaves follow; the theme switch is a Core feature.

![Adding a data point, then prediction, reporting and the dark theme](docs/media/analytics.gif)

### Team Board: a leaf on top of a branch

Tasks are planned in the `projects` branch. The `kanban` leaf renders the same tasks through the `projects.tasks` and `projects.move` capabilities, with drag and drop and keyboard-reachable arrow buttons.

![Creating a task in Projects, then dragging cards across the Kanban board](docs/media/board.gif)

## Why not Streamlit, Gradio or Dash?

They answer "how do I show my computation in a browser?". µKernel answers "how do I assemble a product from modules I reuse from one product to the next?". The overlap is real (Python on the server, a browser UI, no frontend toolchain), the unit of work is not:

| | Streamlit | Gradio | Dash | µKernel |
|---|---|---|---|---|
| Unit of work | a script | a function or a `Blocks` | an app (layout and callbacks) | an installable module with a manifest |
| UI written in | Python | Python | Python | native JavaScript (any framework) served as static assets |
| Execution model | script reruns on interaction | function call | callbacks | REST API and a client |
| Structure | one script or pages | one interface | pages | Soft / Branch / Leaf tree plus a capability graph |
| Reuse | copy code, or pip components | same | same | install the module in any compatible product |
| Checked before startup | no | no | no | missing or incompatible dependencies, cycles, SDK version |
| Permissions, storage, events | outside the core model | outside the core model | outside the core model | in the Core, inherited along the tree |
| Visual identity | app theme | themes | your choice | tokens set by the Soft, applied to every plugin |

The costs are real too:

- A Python-only author cannot write the UI in Python: modules need some JavaScript. For a throwaway prototype, Streamlit or Gradio is much faster.
- It is v1.0: a tiny catalog, no reactive widget library, no hosting offering, a single process.
- The kernel is not a sandbox: install only trusted plugins.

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

## Run the catalog from this repository

To work on µKernel itself or try the examples (Python 3.11+, from the repository root):

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]' -e plugins/data -e plugins/report -e plugins/ml -e plugins/projects -e plugins/kanban
ukernel run --config examples/soft.toml
```

Open http://127.0.0.1:8000 (API documentation: `/docs`). On Windows activate with `.venv\Scripts\activate`.

## Plugin catalog

| Package (local install path) | ID | Kind | Status |
|---|---|---|---|
| `plugins/data` | `data` | Branch | Editable dataset (table, CSV import), `data.query` capability, chart components (`scatterChart`, `barChart`, `sparkline`) |
| `plugins/report` | `report` | Leaf of data | Summary statistics, distribution, CSV export |
| `plugins/ml` | `ml` | Leaf of data | Ordinary least squares: slope, intercept, R², prediction |
| `plugins/projects` | `projects` | Branch | Persistent tasks with priorities, optional demo seed |
| `plugins/kanban` | `kanban` | Leaf of projects | Drag-and-drop workflow board |
| Future: PCA / classification | — | Leaves of data | Planned |

Each package has its own `pyproject.toml` and can be installed into the same virtual environment as the kernel. These packages are not published to PyPI.

## Build a module

```python
from pathlib import Path
from ukernel import Module

def setup(ctx):
    query = ctx.require('data.query')
    @ctx.router.get('/count')
    def count():
        return {'count': len(query())}

def module():
    return Module('count', 'Count', 'leaf', 'data', requires=('data.query',),
                  assets=Path(__file__).parent / 'static', setup=setup, icon='table')
```

Declare the factory in the plugin package's `pyproject.toml` (`ukernel new-plugin` writes all of this for you):

```toml
[project.entry-points."ukernel.modules"]
count = "uk_count:module"
```

The UI is a native ES module, `static/app.js`, that exports `mount(root, ui)`:

```javascript
export async function mount(root, ui) {
  const { count } = await ui.api('count');
  root.append(
    ui.pageHeader({ title: 'Count', description: 'Rows in the shared dataset.' }),
    ui.stat({ label: 'Rows', value: String(count) }));
  return () => { /* remove listeners or timers */ };
}
```

`ui` provides `api`, `pageHeader`, `stat`, `table`, `badge`, `button`, `tabs`, `emptyState`, `card`, `icon`, `notify(message, 'success' | 'danger')`, `element`. A branch can publish business components for its leaves, for example `import { scatterChart } from '/modules/data/components/chart.js'`.

The module owns its content, not the application shell. Its API lives under `/api/<module-id>/` and assets under `/modules/<module-id>/`. Python service contracts can be reused without HTTP inside the process. Async startup/shutdown hooks are optional; setup is synchronous. Full reference: [Plugin SDK](docs/PLUGIN-SDK.md).

## Navigation, accounts and administration

The shell offers two layouts of the same navigation tree. The **sidebar** is collapsible (icons only, remembered per browser) with expandable sections and a drawer on phones. The **header menu** shows each top-level module as a menu whose drop-down lists its sub-pages (Data → Linear regression, Reporting). The reader can switch with the button in the top bar; the Soft sets the default:

```toml
[shell]
navigation = "sidebar"   # or "header"
collapsed = false

[auth]
enabled = true           # optional: without it every visitor is a local administrator
guest = true             # adds a "Continue as guest" button (read-only by default)
```

![First-run setup, creating an account, the security log, collapsing the sidebar, then the header menu](docs/media/admin.gif)

With authentication on, the first visit to a new instance shows a setup screen (loopback only) that creates the administrator. Administrators then get an **Administration** section: Overview (version, uptime, sessions, sign-in activity), Accounts (create, edit, disable, delete; roles `admin`, `member`, `guest` or custom permissions picked from what the installed modules declare), Modules (the capability inventory) and Security log (sign-ins, failures, account changes). Authentication is entirely optional: with `enabled = false` nothing changes for a local tool.

## Design system

Every product looks like one family because the Core owns the shell, the components and the tokens, and the Soft supplies only an identity:

```toml
[theme]
brand = "#1D4ED8"        # light-mode brand color (white text on it must reach 4.5:1)
brand_dark = "#7AA2FF"   # optional dark-mode brand color
radius = "6px"           # optional: sharp (6px) to soft (16px)
```

The Core derives hover, tint, focus and dark-mode values, validates the brand contrast in `ukernel check`, and exposes semantic tokens (`--surface`, `--text`, `--success`, `--series-1`…) that plugins use instead of raw colors. Light and dark themes, an icon set, a tree-shaped navigation, and a validated data-viz palette are included. See the [design system and brand guidelines](docs/DESIGN-SYSTEM.md) and the [live specimen](docs/design/specimen.html).

## Development and quality

```sh
pytest -q
```

Continuous integration ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)) runs on every push to `main` and on every pull request. A `test` job installs the core and all catalog plugins on Python 3.11 and 3.12, runs the tests with a 90 % coverage gate, and runs `ukernel check` on every file in `examples/` so the examples cannot rot. An `audit` job runs ruff (lint, imports, bugbear, security rules), mypy, radon (no function above grade C), bandit and pip-audit on the runtime dependencies. The latest results and the remaining limits are in [docs/AUDIT.md](docs/AUDIT.md).

```sh
pip install -e '.[dev,audit]'
ruff check src tests plugins && mypy src/ukernel && bandit -q -r src plugins && pytest -q --cov
```

Development workflow: define the product configuration, install available branches/leaves, identify missing capabilities, implement the smallest new module, test its contract, then reuse it in future products.


## Changelog

See [CHANGELOG.md](CHANGELOG.md).

## v0.2 — application foundation

This version adds persistent module storage, local authentication, inherited permissions, event dispatch, lifecycle hooks, SDK major validation, CLI scaffolding, and a second independent business branch. See [SDK reference](docs/PLUGIN-SDK.md) and [deployment notes](docs/DEPLOYMENT.md).

### Install the full catalog

```sh
python -m pip install -e '.[dev]' -e plugins/data -e plugins/report -e plugins/ml -e plugins/projects -e plugins/kanban
ukernel modules
ukernel check --config examples/soft.toml
ukernel run --config examples/soft.toml
```

The local demo allows editing a shared dataset (table or CSV import), generating a summary, fitting linear regression with prediction, creating prioritized tasks, and moving tasks through Kanban by drag and drop. State survives restarts. Data and Projects are independent branches; Reporting and ML require Data; Kanban requires Projects. All use the same shell and theme.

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
