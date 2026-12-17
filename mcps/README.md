# Reusable MCP Server Templates

Centralized, secret-free MCP server definitions shared across packs and role profiles.

## Rules & Security Baseline

1. **Supported transports only:** Use **Stdio** (`command`, `args`, `env`) or **Streamable HTTP** (`url` ending in `/mcp`). Legacy HTTP+SSE (`/sse`) endpoints are rejected by `scripts/validate_hub.py`.
2. **Never store live credentials:** Any secret, token, password, or DSN MUST use a `${ENV_VAR}` placeholder (`required_env` documents what each consumer must export locally or in `.env`).
3. **Read-only by default:** Prefer read-only endpoints/accounts (`postgres-readonly`, docs lookups) unless an explicit write workflow requires scoped tokens.

## Included Templates

| ID | Transport | Purpose | Required Env Vars |
| :--- | :--- | :--- | :--- |
| `github` | Stdio (`npx @modelcontextprotocol/server-github`) | Issues, PRs, repo diffs, workflows | `GITHUB_PERSONAL_ACCESS_TOKEN` |
| `terraform` | Stdio (`docker run hashicorp/terraform-mcp-server`) | Provider/module schema & Registry lookup | None |
| `context7` | Streamable HTTP (`https://mcp.context7.com/mcp`) | Up-to-date library/framework docs | None |
| `postgres-readonly` | Stdio (`npx @modelcontextprotocol/server-postgres`) | Read-only SQL schema & query checks | `POSTGRES_READONLY_URL` |
