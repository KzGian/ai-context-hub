# Contributing to ai-context-hub

Contributions of reusable domain packs, hardened MCP server templates, and clean role profiles are welcome via Pull Request.

## Workflow (Fork & Pull Request)

1. **Fork** [`KzGian/ai-context-hub`](https://github.com/KzGian/ai-context-hub) to your own GitHub account and clone your fork.
2. **Create a topic branch** from `main` (for example `feat/pack-observability`).
3. **Add or update** your pack, MCP template, or profile:
   - Packs live under `packs/<kebab-name>/` with `plugin.json`, `rules/AGENTS.md`, `skills/<skill-name>/SKILL.md`, and optional `mcp_config.json`.
   - MCP server templates live under `mcps/servers/<id>.json` and MUST use Stdio or Streamable HTTP (`/mcp`), never legacy `/sse`.
   - All secrets, tokens, keys, or DSNs MUST use `${ENV_VAR}` placeholders — never commit real credentials or organization-private hostnames/emails.
   - Register new packs, MCPs, and profiles in `catalog.json`.
4. **Run local validation** before opening your PR:
   ```bash
   python scripts/validate_hub.py
   trivy fs --scanners secret --exit-code 1 .
   ```
5. **Push** the branch to your fork and open a **Pull Request** targeting `KzGian/ai-context-hub:main`.

Every PR runs automated validation, multi-target profile smoke rendering, and Trivy secret scanning before review.
