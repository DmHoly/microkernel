# Code audit

Run on the working tree before the 1.0 release. Reproduce with `pip install -e '.[dev,audit]'` and the commands below.

| Check | Tool | Result |
|---|---|---|
| Lint, import order, bugbear, security rules, simplifications, pylint-style refactor rules | `ruff check src tests plugins` (rules `E F W I B S C90 UP SIM PL`) | clean |
| Static typing | `mypy src/ukernel` | clean (8 files) |
| Cyclomatic complexity | `radon cc src plugins -n D` | no function above grade C; average A (2.6). `Security.configure` is C (11) |
| Security static analysis | `bandit -r src plugins` | 0 findings (the one low finding, a silent `except` around audit writes, now logs) |
| Dependency vulnerabilities | `pip-audit` on the runtime dependencies (fastapi, starlette, uvicorn, pydantic, anyio, h11, click) | no known vulnerabilities |
| Tests | `pytest --cov` | 43 passed, 97 % line coverage, gate at 90 % |

## What the audit changed
- `cli.main` (complexity 25), `core.create_app` (32) and `core.resolve` (23) were split into focused functions; behaviour is unchanged and covered by the tests.
- The CLI had no tests (58 % coverage); `tests/test_cli.py` now covers scaffolding, `check`, `user-add` and the refusal to bind a non-loopback address without authentication and secure cookies.
- `zip()` calls in the regression plugin are `strict=True`; the audit writer logs failures instead of swallowing them; the login throttle is typed.
- `admin.install` and `Security.install` are route tables (many small handlers in one closure); they carry an explicit `noqa` for complexity and length rather than being split artificially.

## Review of the web surface
- Content-Security-Policy `default-src 'self'` (scripts from the same origin only), `X-Frame-Options: DENY`, `nosniff`.
- No `eval`; the only `innerHTML` uses assign constant markup, all dynamic values go through `textContent`.
- Cookies are HttpOnly, SameSite=Strict (and Secure when configured); state-changing requests need the custom `X-UKernel-Request` header.
- Sessions are stored as SHA-256 digests, passwords as salted scrypt; accounts are enumerable only by administrators; sign-in failures return one generic message.

## Known limits (not bugs, but read them)
- JavaScript is not linted or type-checked: no Node toolchain is part of the project. The shell and plugin assets are plain ES modules; they are exercised end to end in a real browser (Playwright) during development, not in CI.
- The login throttle is in-process and per worker; rate-limit at the reverse proxy for multi-worker deployments.
- Local passwords only: no MFA or SSO. Plugins run with full process privileges and share the browser origin, so install only reviewed packages.
- `pip-audit` reports vulnerabilities in the `pip` bundled with a development virtual environment; they concern the installer, not ukernel or its dependencies. Upgrade pip in your environment.
