# Deployment and trust model

Use a dedicated virtual environment and OS account. Install only reviewed Python distributions; modules run with full process privileges. Browser modules run on the same origin. Static plugin assets are public: never package private data or secrets in them. API access is protected by session and permission checks; internal Python calls are trusted. Use only one worker if depending on the in-process event bus.

For HTTPS deployment use the secure profile, set `secure_cookie = true`, run on loopback behind a TLS reverse proxy, and restrict network access. The CLI refuses non-loopback binding without authentication and secure cookies. This is not a substitute for configuring a firewall or TLS. Add login rate limits at the reverse proxy; no built-in brute-force rate limiting. Sessions are stored as SHA-256 token digests; passwords use salted scrypt. Session cookies are HttpOnly and SameSite Strict; write requests require a custom header. No CORS is enabled by default. Local authentication is not SSO or MFA. API documentation is accessible without authentication; disable or restrict it at the proxy if needed. Avoid sharing the SQLite database across hosts.

Back up the database using SQLite's backup API or stop the application and copy the database; verify restoration. Protect database file permissions. Secrets belong in environment variables or a secret manager, not client-visible configuration. Review plugin authorization and monitor application/proxy logs. Rotate credentials by replacing accounts via a controlled maintenance procedure and revoking their sessions; full account administration UI is not provided.

Health endpoint: `/healthz`. It reports application responsiveness, not database or dependency health.
