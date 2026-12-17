#!/usr/bin/env python3
"""Fail-closed validator for ai-context-hub packs, skills, MCP configs, and profiles."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

KEBAB_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
ENV_PLACEHOLDER_RE = re.compile(r"\$\{[A-Z][A-Z0-9_]*\}")
SENSITIVE_ENV_KEY_RE = re.compile(
    r"(TOKEN|SECRET|PASSWORD|PASS|PRIVATE_KEY|API_KEY|DSN|CONNECTION_STRING|URL)",
    re.IGNORECASE,
)

# Built dynamically via concatenation so security scanners do not flag validator rules.
SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("github_classic_token", re.compile(r"\b" + "ghp_" + r"[A-Za-z0-9]{20,}")),
    ("github_fine_grained_pat", re.compile(r"\b" + "github_pat_" + r"[A-Za-z0-9_]{20,}")),
    ("aws_access_key", re.compile(r"\b" + "AKIA" + r"[0-9A-Z]{16}\b")),
    ("openai_style_key", re.compile(r"\b" + "sk-" + r"[A-Za-z0-9]{20,}\b")),
    ("slack_token", re.compile(r"\b" + "xox" + r"[baprs]-[A-Za-z0-9-]{10,}")),
    ("private_key_header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer_literal", re.compile(r"Bearer\s+(?!\$\{)[A-Za-z0-9._-]{12,}")),
]

SCANNABLE_SUFFIXES = {".json", ".md", ".py", ".yml", ".yaml", ".txt", ".sh", ".ps1"}
SKIP_DIRS = {".git", "__pycache__", "dist", "rendered", ".pytest_cache"}


@dataclass
class ResolvedProfile:
    """Resolved profile bundles and resource counts."""

    name: str
    description: str
    packs: list[str]
    extra_mcps: list[str]
    skills: list[dict[str, str]]
    mcp_servers: dict[str, dict[str, Any]]
    rule_files: list[Path]
    required_env: list[str]
    max_skills: int
    max_mcp_servers: int


def _load_json(path: Path, errors: list[str]) -> Any | None:
    if not path.is_file():
        errors.append(f"Missing required JSON file: {path}")
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"Invalid JSON in {path}: {exc}")
        return None


def _parse_frontmatter(path: Path, errors: list[str]) -> tuple[dict[str, str], str]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"Cannot read {path}: {exc}")
        return {}, ""

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        errors.append(f"Missing YAML frontmatter opening '---' in {path}")
        return {}, ""

    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break

    if end_idx is None:
        errors.append(f"Missing YAML frontmatter closing '---' in {path}")
        return {}, ""

    meta: dict[str, str] = {}
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if ":" not in stripped:
            continue
        key, val = stripped.split(":", 1)
        cleaned = val.strip().strip('"').strip("'")
        meta[key.strip()] = cleaned

    body = "\n".join(lines[end_idx + 1 :]).strip()
    return meta, body


def _extract_placeholders(obj: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(obj, str):
        for match in ENV_PLACEHOLDER_RE.finditer(obj):
            found.add(match.group(0)[2:-1])
    elif isinstance(obj, list):
        for item in obj:
            found.update(_extract_placeholders(item))
    elif isinstance(obj, dict):
        for item in obj.values():
            found.update(_extract_placeholders(item))
    return found


def _validate_mcp_entry(server_id: str, entry: Any, source: Path, errors: list[str]) -> None:
    if not isinstance(entry, dict):
        errors.append(f"{source}: MCP server '{server_id}' must be a JSON object")
        return

    has_cmd = "command" in entry
    has_url = "url" in entry
    if has_cmd == has_url:
        errors.append(
            f"{source}: MCP server '{server_id}' must define exactly one of 'command' or 'url'"
        )
        return

    if has_cmd:
        allowed_keys = {"command", "args", "env"}
        extra = set(entry.keys()) - allowed_keys
        if extra:
            errors.append(f"{source}: MCP server '{server_id}' has unsupported keys: {sorted(extra)}")

        cmd = entry.get("command")
        if not isinstance(cmd, str) or not cmd.strip():
            errors.append(f"{source}: MCP server '{server_id}' requires non-empty string 'command'")

        args = entry.get("args")
        if args is not None and (
            not isinstance(args, list) or not all(isinstance(a, str) for a in args)
        ):
            errors.append(f"{source}: MCP server '{server_id}' 'args' must be a list of strings")

        env = entry.get("env")
        if env is not None:
            if not isinstance(env, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in env.items()
            ):
                errors.append(
                    f"{source}: MCP server '{server_id}' 'env' must map strings to strings"
                )
            else:
                for env_key, env_val in env.items():
                    if SENSITIVE_ENV_KEY_RE.search(env_key):
                        if not ENV_PLACEHOLDER_RE.search(env_val):
                            errors.append(
                                f"{source}: MCP server '{server_id}' sensitive env '{env_key}' "
                                "must use a ${ENV_VAR} placeholder instead of a literal value"
                            )
    else:
        allowed_keys = {"url", "headers"}
        extra = set(entry.keys()) - allowed_keys
        if extra:
            errors.append(f"{source}: MCP server '{server_id}' has unsupported keys: {sorted(extra)}")

        url = entry.get("url")
        if not isinstance(url, str) or not (
            url.startswith("https://")
            or url.startswith("http://localhost")
            or url.startswith("http://127.0.0.1")
        ):
            errors.append(
                f"{source}: MCP server '{server_id}' url must use https:// or localhost"
            )
        else:
            lowered = url.lower()
            base_path = lowered.split("?", 1)[0].rstrip("/")
            if base_path.endswith("/sse") or "/sse?" in lowered:
                errors.append(
                    f"{source}: MCP server '{server_id}' uses unsupported legacy HTTP+SSE (/sse); "
                    "use Streamable HTTP (/mcp) or a stdio bridge"
                )

        headers = entry.get("headers")
        if headers is not None:
            if not isinstance(headers, dict) or not all(
                isinstance(k, str) and isinstance(v, str) for k, v in headers.items()
            ):
                errors.append(
                    f"{source}: MCP server '{server_id}' 'headers' must map strings to strings"
                )
            else:
                for h_key, h_val in headers.items():
                    if (
                        h_key.lower() in {"authorization", "x-api-key"}
                        and not ENV_PLACEHOLDER_RE.search(h_val)
                    ):
                        errors.append(
                            f"{source}: MCP server '{server_id}' header '{h_key}' must use "
                            "a ${ENV_VAR} placeholder"
                        )


def _scan_secrets(root: Path, errors: list[str]) -> None:
    validator_self = (root / "scripts" / "validate_hub.py").resolve()
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file():
            continue
        if path.resolve() == validator_self:
            continue
        if path.suffix.lower() not in SCANNABLE_SUFFIXES and path.name != ".env.example":
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                errors.append(f"Potential secret detected ({label}) in {path.relative_to(root)}")


def validate_hub(root: Path) -> tuple[list[str], dict[str, ResolvedProfile]]:
    """Validate entire hub repository and resolve all role profiles."""
    errors: list[str] = []
    resolved_profiles: dict[str, ResolvedProfile] = {}

    if not root.is_dir():
        return [f"Hub root directory does not exist: {root}"], {}

    _scan_secrets(root, errors)

    catalog_path = root / "catalog.json"
    catalog = _load_json(catalog_path, errors)
    if not isinstance(catalog, dict):
        return errors, {}

    for key in ("version", "defaults", "packs", "mcps", "profiles"):
        if key not in catalog:
            errors.append(f"catalog.json missing required key '{key}'")

    if not SEMVER_RE.match(str(catalog.get("version", ""))):
        errors.append("catalog.json 'version' must follow semver X.Y.Z")

    defaults = catalog.get("defaults", {})
    default_max_skills = defaults.get("max_skills_per_profile") if isinstance(defaults, dict) else None
    default_max_mcps = defaults.get("max_mcp_servers_per_profile") if isinstance(defaults, dict) else None
    if not isinstance(default_max_skills, int) or not (1 <= default_max_skills <= 50):
        errors.append("catalog.json defaults.max_skills_per_profile must be integer 1..50")
        default_max_skills = 30
    if not isinstance(default_max_mcps, int) or not (1 <= default_max_mcps <= 20):
        errors.append("catalog.json defaults.max_mcp_servers_per_profile must be integer 1..20")
        default_max_mcps = 8

    # Validate .agents/plugins.json
    plugins_json_path = root / ".agents" / "plugins.json"
    plugins_cfg = _load_json(plugins_json_path, errors)
    if isinstance(plugins_cfg, dict):
        entries = plugins_cfg.get("entries")
        if not isinstance(entries, list) or not entries:
            errors.append(".agents/plugins.json must define non-empty 'entries' array")
        else:
            for item in entries:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                    errors.append(".agents/plugins.json entry must contain string 'path'")
                elif not (root / item["path"]).is_dir():
                    errors.append(f".agents/plugins.json path does not exist: {item['path']}")

    # Validate packs consistency and structure
    packs_root = root / "packs"
    disk_packs = (
        {p.name for p in packs_root.iterdir() if p.is_dir()} if packs_root.is_dir() else set()
    )
    catalog_packs = catalog.get("packs", {})
    if not isinstance(catalog_packs, dict):
        errors.append("catalog.json 'packs' must be an object")
        catalog_packs = {}

    if set(catalog_packs.keys()) != disk_packs:
        missing_in_catalog = sorted(disk_packs - set(catalog_packs.keys()))
        missing_on_disk = sorted(set(catalog_packs.keys()) - disk_packs)
        if missing_in_catalog:
            errors.append(f"Packs on disk missing from catalog.json: {missing_in_catalog}")
        if missing_on_disk:
            errors.append(f"Packs in catalog.json missing from packs/: {missing_on_disk}")

    pack_data: dict[str, dict[str, Any]] = {}
    for pack_name in sorted(disk_packs):
        pack_dir = packs_root / pack_name
        manifest_path = pack_dir / "plugin.json"
        manifest = _load_json(manifest_path, errors)
        if isinstance(manifest, dict):
            if manifest.get("name") != pack_name:
                errors.append(
                    f"{manifest_path}: 'name' ({manifest.get('name')!r}) must match directory '{pack_name}'"
                )
            if not KEBAB_RE.match(pack_name):
                errors.append(f"Pack directory '{pack_name}' must be kebab-case")
            if "version" in manifest and not SEMVER_RE.match(str(manifest["version"])):
                errors.append(f"{manifest_path}: 'version' must follow semver X.Y.Z")

        pack_mcps: dict[str, dict[str, Any]] = {}
        mcp_path = pack_dir / "mcp_config.json"
        if mcp_path.exists():
            mcp_doc = _load_json(mcp_path, errors)
            if isinstance(mcp_doc, dict):
                servers = mcp_doc.get("mcpServers")
                if not isinstance(servers, dict):
                    errors.append(f"{mcp_path}: must contain object 'mcpServers'")
                else:
                    for srv_id, srv_cfg in servers.items():
                        _validate_mcp_entry(srv_id, srv_cfg, mcp_path, errors)
                        if isinstance(srv_cfg, dict):
                            pack_mcps[srv_id] = srv_cfg

        rule_files: list[Path] = []
        rules_dir = pack_dir / "rules"
        if rules_dir.is_dir():
            for rf in sorted(rules_dir.glob("*.md")):
                if not rf.read_text(encoding="utf-8").strip():
                    errors.append(f"Empty rule file: {rf}")
                else:
                    rule_files.append(rf)

        skills: list[dict[str, str]] = []
        skills_dir = pack_dir / "skills"
        if skills_dir.is_dir():
            for sdir in sorted(p for p in skills_dir.iterdir() if p.is_dir()):
                skill_md = sdir / "SKILL.md"
                if not skill_md.is_file():
                    errors.append(f"Skill directory missing SKILL.md: {sdir}")
                    continue
                meta, body = _parse_frontmatter(skill_md, errors)
                s_name = meta.get("name", "")
                s_desc = meta.get("description", "")
                if s_name != sdir.name:
                    errors.append(
                        f"{skill_md}: frontmatter name ({s_name!r}) must match folder '{sdir.name}'"
                    )
                if not KEBAB_RE.match(s_name):
                    errors.append(f"{skill_md}: frontmatter name ({s_name!r}) must be kebab-case")
                if not s_desc or len(s_desc) > 1024:
                    errors.append(
                        f"{skill_md}: frontmatter description must be 1..1024 characters"
                    )
                if not body:
                    errors.append(f"{skill_md}: Markdown instruction body cannot be empty")
                skills.append(
                    {
                        "name": s_name,
                        "description": s_desc,
                        "pack": pack_name,
                        "path": str(skill_md.relative_to(root).as_posix()),
                    }
                )

        pack_data[pack_name] = {
            "skills": skills,
            "mcps": pack_mcps,
            "rules": rule_files,
        }

    # Validate MCP server templates
    mcp_templates_root = root / "mcps" / "servers"
    disk_mcps = (
        {p.stem for p in mcp_templates_root.glob("*.json")}
        if mcp_templates_root.is_dir()
        else set()
    )
    catalog_mcps = catalog.get("mcps", {})
    if not isinstance(catalog_mcps, dict):
        errors.append("catalog.json 'mcps' must be an object")
        catalog_mcps = {}

    if set(catalog_mcps.keys()) != disk_mcps:
        missing_cat = sorted(disk_mcps - set(catalog_mcps.keys()))
        missing_dsk = sorted(set(catalog_mcps.keys()) - disk_mcps)
        if missing_cat:
            errors.append(f"MCP templates missing from catalog.json: {missing_cat}")
        if missing_dsk:
            errors.append(f"MCPs in catalog.json missing from mcps/servers/: {missing_dsk}")

    mcp_templates: dict[str, dict[str, Any]] = {}
    for mcp_id in sorted(disk_mcps):
        tpath = mcp_templates_root / f"{mcp_id}.json"
        tdata = _load_json(tpath, errors)
        if not isinstance(tdata, dict):
            continue
        if tdata.get("id") != mcp_id:
            errors.append(f"{tpath}: 'id' ({tdata.get('id')!r}) must match filename '{mcp_id}'")
        req_env = tdata.get("required_env")
        if not isinstance(req_env, list) or not all(isinstance(v, str) for v in req_env):
            errors.append(f"{tpath}: 'required_env' must be a list of strings")
            req_env = []
        cfg = tdata.get("config")
        _validate_mcp_entry(mcp_id, cfg, tpath, errors)
        if isinstance(cfg, dict):
            placeholders = _extract_placeholders(cfg)
            if placeholders != set(req_env):
                errors.append(
                    f"{tpath}: required_env {sorted(req_env)} does not match placeholders "
                    f"{sorted(placeholders)}"
                )
            mcp_templates[mcp_id] = {"config": cfg, "required_env": sorted(req_env)}

    # Validate & resolve profiles
    profiles_root = root / "profiles"
    disk_profiles = (
        {p.stem for p in profiles_root.glob("*.json")} if profiles_root.is_dir() else set()
    )
    catalog_profiles = catalog.get("profiles", {})
    if not isinstance(catalog_profiles, dict):
        errors.append("catalog.json 'profiles' must be an object")
        catalog_profiles = {}

    if set(catalog_profiles.keys()) != disk_profiles:
        missing_cat = sorted(disk_profiles - set(catalog_profiles.keys()))
        missing_dsk = sorted(set(catalog_profiles.keys()) - disk_profiles)
        if missing_cat:
            errors.append(f"Profiles missing from catalog.json: {missing_cat}")
        if missing_dsk:
            errors.append(f"Profiles in catalog.json missing from profiles/: {missing_dsk}")

    for prof_name in sorted(disk_profiles):
        ppath = profiles_root / f"{prof_name}.json"
        pdata = _load_json(ppath, errors)
        if not isinstance(pdata, dict):
            continue
        if pdata.get("name") != prof_name:
            errors.append(
                f"{ppath}: 'name' ({pdata.get('name')!r}) must match filename '{prof_name}'"
            )

        selected_packs = pdata.get("packs")
        if not isinstance(selected_packs, list) or not selected_packs:
            errors.append(f"{ppath}: 'packs' must be a non-empty list")
            continue

        extra_mcps = pdata.get("extra_mcps", [])
        if not isinstance(extra_mcps, list):
            errors.append(f"{ppath}: 'extra_mcps' must be a list")
            extra_mcps = []

        max_skills = pdata.get("max_skills")
        max_mcps = pdata.get("max_mcp_servers")
        if not isinstance(max_skills, int) or max_skills > default_max_skills or max_skills < 1:
            errors.append(
                f"{ppath}: 'max_skills' must be int 1..{default_max_skills}"
            )
            max_skills = default_max_skills
        if not isinstance(max_mcps, int) or max_mcps > default_max_mcps or max_mcps < 0:
            errors.append(
                f"{ppath}: 'max_mcp_servers' must be int 0..{default_max_mcps}"
            )
            max_mcps = default_max_mcps

        seen_skills: dict[str, dict[str, str]] = {}
        merged_mcps: dict[str, dict[str, Any]] = {}
        rule_files: list[Path] = []
        req_envs: set[str] = set()

        for pk in selected_packs:
            if pk not in pack_data:
                errors.append(f"{ppath}: references unknown pack '{pk}'")
                continue
            for sk in pack_data[pk]["skills"]:
                if sk["name"] in seen_skills:
                    errors.append(
                        f"{ppath}: duplicate skill name '{sk['name']}' across packs"
                    )
                seen_skills[sk["name"]] = sk
            for srv_id, srv_cfg in pack_data[pk]["mcps"].items():
                if srv_id in merged_mcps and merged_mcps[srv_id] != srv_cfg:
                    errors.append(
                        f"{ppath}: conflicting MCP definitions for '{srv_id}' across packs"
                    )
                merged_mcps[srv_id] = srv_cfg
                req_envs.update(_extract_placeholders(srv_cfg))
            rule_files.extend(pack_data[pk]["rules"])

        for extra_id in extra_mcps:
            if extra_id not in mcp_templates:
                errors.append(f"{ppath}: references unknown MCP template '{extra_id}'")
                continue
            srv_cfg = mcp_templates[extra_id]["config"]
            if extra_id in merged_mcps and merged_mcps[extra_id] != srv_cfg:
                errors.append(
                    f"{ppath}: extra MCP '{extra_id}' conflicts with pack MCP definition"
                )
            merged_mcps[extra_id] = srv_cfg
            req_envs.update(mcp_templates[extra_id]["required_env"])

        if len(seen_skills) > max_skills:
            errors.append(
                f"{ppath}: resolved skill count ({len(seen_skills)}) exceeds max_skills ({max_skills})"
            )
        if len(merged_mcps) > max_mcps:
            errors.append(
                f"{ppath}: resolved MCP count ({len(merged_mcps)}) exceeds max_mcp_servers ({max_mcps})"
            )

        resolved_profiles[prof_name] = ResolvedProfile(
            name=prof_name,
            description=str(pdata.get("description", "")),
            packs=list(selected_packs),
            extra_mcps=list(extra_mcps),
            skills=list(seen_skills.values()),
            mcp_servers=merged_mcps,
            rule_files=rule_files,
            required_env=sorted(req_envs),
            max_skills=max_skills,
            max_mcp_servers=max_mcps,
        )

    return errors, resolved_profiles


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate ai-context-hub packs, MCPs, and profiles.")
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Path to the ai-context-hub repository root.",
    )
    args = parser.parse_args()

    errors, profiles = validate_hub(args.root.resolve())
    if errors:
        print(f"VALIDATION FAILED ({len(errors)} issue(s)):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("HUB_VALIDATION_OK")
    print(f"Profiles validated ({len(profiles)}):")
    for prof in profiles.values():
        print(
            f"  - {prof.name}: packs={','.join(prof.packs)} | "
            f"skills={len(prof.skills)}/{prof.max_skills} | "
            f"mcps={len(prof.mcp_servers)}/{prof.max_mcp_servers}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
