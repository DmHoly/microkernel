# Changelog

## 1.0.1 — 2026-12-06

### Fixed
- The Kanban plugin now declares the `projects.write` permission it checks, so `ukernel check` no longer warns and administrators can grant it from its own entry.

## 1.0.0 — 2026-12-06

### Added
- Collapsible sidebar and an alternative header menu with drop-down sub-pages; layout switch in the top bar, default set by `[shell]`.
- Optional accounts: first-run administrator setup, roles (`admin`, `member`, `guest`, custom), guest sessions, password change, per-account permissions chosen from the catalogue modules declare (`Module(permissions=...)`).
- Administration section: overview, accounts, module inventory, security log (`/kernel/api/admin/*`, administrators only).
- Sign-in throttling (429 + `Retry-After`) and a bounded audit trail.
- `ui.notice`, `ui.field`, `ui.dialog` in the plugin SDK.
- Code audit tooling (ruff, mypy, radon, bandit, pip-audit, coverage gate) and an `audit` CI job; report in `docs/AUDIT.md`.

### Changed
- `create_app`, `resolve` and the CLI were split into small functions (complexity grade D → B or better).
- `ukernel init` (secure profile) now points at the first-run screen instead of requiring `user-add`.

## 0.2.0
Design system, rebuilt plugin catalog, quickstart, CI.
