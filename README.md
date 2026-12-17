# ai-context-hub

Centralized, validated, zero-secret repository for sharing **MCP server templates**, **agent skills (`SKILL.md`)**, **engineering rules (`AGENTS.md`)**, and **role profiles** across Antigravity, Claude Code, Codex, and Cursor without exceeding context or skill-capacity budgets.

## Architecture

```mermaid
flowchart LR
    Hub["ai-context-hub"] --> Packs["packs/ (Domain Plugins: tech & process)"]
    Hub --> MCPs["mcps/servers/ (Secret-free MCP Templates)"]
    Hub --> Profiles["profiles/ (Budget-capped Role Bundles)"]
    Packs --> Val["scripts/validate_hub.py"]
    MCPs --> Val
    Profiles --> Val
    Val --> Render["scripts/render_profile.py"]
    Render --> AGY["Antigravity (.agents/plugins.json + mcp_config.json)"]
    Render --> Claude["Claude Code (.mcp.json + CLAUDE.md)"]
    Render --> Generic["Codex / Cursor (AGENTS.md + mcp.json)"]
```

## Directory Layout

- `catalog.json`: Central index of packs, MCP templates, profiles, and global capacity guardrails (`max_skills_per_profile`, `max_mcp_servers_per_profile`).
- `schemas/`: Draft 2020-12 JSON Schemas for `catalog.json`, `plugin.json`, `mcp_config.json`, and `profile.json`.
- `.agents/plugins.json`: Auto-registers `packs/` when this repository is opened in Antigravity.
- `packs/`: Self-contained plugin bundles (`plugin.json`, `rules/AGENTS.md`, `skills/<name>/SKILL.md`, optional `mcp_config.json`):
  - `packs/terraform-aws/` — Pure modular Terraform, external JSON policies, pre-write module review.
  - `packs/k8s-mlops/` — Kubernetes container hardening, probes, NetworkPolicies, OIDC MLOps workflows.
  - `packs/process-code-review/` — Evidence-first PR audit checklist and blameless incident postmortem.
- `mcps/servers/`: Secret-free reusable MCP templates (`github`, `terraform`, `context7`, `postgres-readonly`) enforcing `${ENV_VAR}` placeholders and Streamable HTTP/Stdio (blocking legacy `/sse`).
- `profiles/`: Role compositions (`core-minimal`, `devops-terraform`, `platform-mlops`) with explicit skill and MCP server caps to avoid tool/skill bloat.

## Validate Locally (Python 3.12 stdlib only)

```powershell
python scripts/validate_hub.py
python -m unittest discover -s tests -v
trivy fs --scanners secret --exit-code 1 .
```

## Render a Profile for Any LLM Client

```powershell
# Antigravity (.agents/plugins.json + mcp_config.json + .env.example)
python scripts/render_profile.py --profile platform-mlops --target antigravity --out dist\antigravity

# Claude Code (.mcp.json + CLAUDE.md + .env.example)
python scripts/render_profile.py --profile platform-mlops --target claude --out dist\claude

# Codex / Cursor / Generic (AGENTS.md + mcp.json + .env.example)
python scripts/render_profile.py --profile devops-terraform --target generic --out dist\generic
```

## Adding a New Pack or MCP Template

1. Create `packs/<new-pack>/` with `plugin.json` (`"name": "<new-pack>"`), `rules/AGENTS.md`, and `skills/<kebab-name>/SKILL.md`.
2. Register the pack in `catalog.json` and include it in the appropriate `profiles/*.json`.
3. Re-run `python scripts/validate_hub.py` and `python -m unittest discover -s tests -v` before committing.
