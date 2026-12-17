#!/usr/bin/env python3
"""Render cross-agent configurations from an ai-context-hub role profile."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from validate_hub import ResolvedProfile, validate_hub


def _render_env_example(profile: ResolvedProfile) -> str:
    if not profile.required_env:
        return "# No environment variables required for this profile.\n"
    lines = [
        "# Export these variables locally before starting MCP servers (never commit .env):",
        *[f"{var_name}=" for var_name in profile.required_env],
    ]
    return "\n".join(lines) + "\n"


def _merge_rules_markdown(root: Path, profile: ResolvedProfile, header: str) -> str:
    parts = [
        f"# {header}",
        "",
        f"Generated from `ai-context-hub` profile **`{profile.name}`**: {profile.description}",
        "",
        "## Active Packs & Skills",
        "",
    ]
    for skill in profile.skills:
        parts.append(
            f"- `{skill['name']}` ({skill['pack']}): `{skill['path']}` — {skill['description']}"
        )

    parts.extend(["", "## Consolidated Rules", ""])
    for rule_file in profile.rule_files:
        rel = rule_file.relative_to(root).as_posix()
        content = rule_file.read_text(encoding="utf-8").strip()
        parts.extend([f"<!-- source: {rel} -->", content, ""])

    return "\n".join(parts).rstrip() + "\n"


def render_profile(
    root: Path,
    profile_name: str,
    target: str,
    out_dir: Path,
) -> None:
    """Validate hub and write target-specific config bundle to out_dir."""
    errors, profiles = validate_hub(root)
    if errors:
        joined = "\n".join(f"  - {e}" for e in errors)
        raise ValueError(f"Hub validation failed before render:\n{joined}")

    if profile_name not in profiles:
        available = ", ".join(sorted(profiles.keys()))
        raise KeyError(f"Unknown profile '{profile_name}'. Available: {available}")

    profile = profiles[profile_name]
    out_dir.mkdir(parents=True, exist_ok=True)
    mcp_payload = {"mcpServers": profile.mcp_servers}
    env_text = _render_env_example(profile)

    if target == "antigravity":
        agents_dir = out_dir / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        packs_path = (root / "packs").resolve().as_posix()
        plugins_manifest = {
            "entries": [
                {
                    "path": packs_path,
                    "include_only": profile.packs,
                }
            ]
        }
        (agents_dir / "plugins.json").write_text(
            json.dumps(plugins_manifest, indent=2) + "\n", encoding="utf-8"
        )
        (out_dir / "mcp_config.json").write_text(
            json.dumps(mcp_payload, indent=2) + "\n", encoding="utf-8"
        )
        (out_dir / ".env.example").write_text(env_text, encoding="utf-8")
        summary = [
            f"# Antigravity Profile Bundle: {profile.name}",
            "",
            f"- `.agents/plugins.json`: loads `{profile.packs}` from `{packs_path}`",
            f"- `mcp_config.json`: {len(profile.mcp_servers)} server(s) ({', '.join(profile.mcp_servers.keys()) or 'none'})",
            f"- Skills budget: {len(profile.skills)}/{profile.max_skills}",
            f"- MCP budget: {len(profile.mcp_servers)}/{profile.max_mcp_servers}",
        ]
        (out_dir / "PROFILE_SUMMARY.md").write_text(
            "\n".join(summary) + "\n", encoding="utf-8"
        )

    elif target == "claude":
        (out_dir / ".mcp.json").write_text(
            json.dumps(mcp_payload, indent=2) + "\n", encoding="utf-8"
        )
        (out_dir / "CLAUDE.md").write_text(
            _merge_rules_markdown(root, profile, "CLAUDE.md"), encoding="utf-8"
        )
        (out_dir / ".env.example").write_text(env_text, encoding="utf-8")

    elif target == "generic":
        (out_dir / "mcp.json").write_text(
            json.dumps(mcp_payload, indent=2) + "\n", encoding="utf-8"
        )
        (out_dir / "AGENTS.md").write_text(
            _merge_rules_markdown(root, profile, "AGENTS.md"), encoding="utf-8"
        )
        (out_dir / ".env.example").write_text(env_text, encoding="utf-8")

    else:
        raise ValueError(f"Unsupported target '{target}'. Expected antigravity, claude, or generic.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Render an ai-context-hub profile for an LLM client.")
    parser.add_argument("--profile", required=True, help="Profile name from profiles/*.json")
    parser.add_argument(
        "--target",
        required=True,
        choices=["antigravity", "claude", "generic"],
        help="Target agent format",
    )
    parser.add_argument("--out", required=True, type=Path, help="Output directory")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to the ai-context-hub repository root",
    )
    args = parser.parse_args()

    try:
        render_profile(args.root.resolve(), args.profile, args.target, args.out.resolve())
    except (ValueError, KeyError) as exc:
        print(f"RENDER_ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"RENDER_OK: profile={args.profile} target={args.target} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
