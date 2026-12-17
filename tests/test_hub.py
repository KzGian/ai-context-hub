"""Unit and negative-mutation test suite for ai-context-hub."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HUB_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = HUB_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from render_profile import render_profile  # noqa: E402
from validate_hub import validate_hub  # noqa: E402


def _copy_hub(tmp_dir: Path) -> Path:
    dest = tmp_dir / "hub"
    shutil.copytree(
        HUB_ROOT,
        dest,
        ignore=shutil.ignore_patterns(".git", "__pycache__", "rendered", "dist"),
    )
    return dest


class HubValidationTests(unittest.TestCase):
    """Positive and negative-mutation tests for hub validator and renderer."""

    def test_live_hub_passes_validation(self) -> None:
        errors, profiles = validate_hub(HUB_ROOT)
        self.assertEqual(errors, [])
        self.assertEqual(
            set(profiles.keys()),
            {"core-minimal", "devops-terraform", "platform-mlops"},
        )
        self.assertEqual(len(profiles["platform-mlops"].skills), 4)
        self.assertEqual(len(profiles["platform-mlops"].mcp_servers), 3)

    def test_render_all_targets_for_platform_mlops(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_base = Path(tmp)

            ag_dir = out_base / "antigravity"
            render_profile(HUB_ROOT, "platform-mlops", "antigravity", ag_dir)
            plugins_data = json.loads((ag_dir / ".agents" / "plugins.json").read_text(encoding="utf-8"))
            self.assertEqual(
                plugins_data["entries"][0]["include_only"],
                ["terraform-aws", "k8s-mlops", "process-code-review"],
            )
            ag_mcp = json.loads((ag_dir / "mcp_config.json").read_text(encoding="utf-8"))
            self.assertEqual(set(ag_mcp["mcpServers"].keys()), {"terraform", "context7", "github"})
            self.assertIn("GITHUB_PERSONAL_ACCESS_TOKEN=", (ag_dir / ".env.example").read_text(encoding="utf-8"))

            cl_dir = out_base / "claude"
            render_profile(HUB_ROOT, "platform-mlops", "claude", cl_dir)
            cl_mcp = json.loads((cl_dir / ".mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(set(cl_mcp["mcpServers"].keys()), {"terraform", "context7", "github"})
            cl_md = (cl_dir / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("terraform-module-review", cl_md)
            self.assertIn("k8s-manifest-hardening", cl_md)

            gen_dir = out_base / "generic"
            render_profile(HUB_ROOT, "platform-mlops", "generic", gen_dir)
            gen_mcp = json.loads((gen_dir / "mcp.json").read_text(encoding="utf-8"))
            self.assertEqual(set(gen_mcp["mcpServers"].keys()), {"terraform", "context7", "github"})
            self.assertIn("# AGENTS.md", (gen_dir / "AGENTS.md").read_text(encoding="utf-8"))

    def test_mutation_rejects_hardcoded_github_token(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            fake_token = "ghp_" + "A1B2C3D4E5" * 4
            cfg_path = hub / "packs" / "terraform-aws" / "mcp_config.json"
            data = json.loads(cfg_path.read_text(encoding="utf-8"))
            data["mcpServers"]["github-bad"] = {
                "command": "npx",
                "args": ["-y", "@modelcontextprotocol/server-github"],
                "env": {"GITHUB_PERSONAL_ACCESS_TOKEN": fake_token},
            }
            cfg_path.write_text(json.dumps(data), encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("github_classic_token" in e for e in errors), errors)

    def test_mutation_rejects_non_placeholder_sensitive_env(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            gh_tpl = hub / "mcps" / "servers" / "github.json"
            data = json.loads(gh_tpl.read_text(encoding="utf-8"))
            data["config"]["env"]["GITHUB_PERSONAL_ACCESS_TOKEN"] = "literal-secret-value"
            gh_tpl.write_text(json.dumps(data), encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("${ENV_VAR} placeholder" in e for e in errors), errors)

    def test_mutation_rejects_legacy_sse_endpoint(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            ctx_tpl = hub / "mcps" / "servers" / "context7.json"
            data = json.loads(ctx_tpl.read_text(encoding="utf-8"))
            data["config"]["url"] = "https://mcp.example.com/sse"
            ctx_tpl.write_text(json.dumps(data), encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("HTTP+SSE (/sse)" in e for e in errors), errors)

    def test_mutation_rejects_skill_frontmatter_name_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            skill_md = hub / "packs" / "k8s-mlops" / "skills" / "k8s-manifest-hardening" / "SKILL.md"
            text = skill_md.read_text(encoding="utf-8").replace(
                "name: k8s-manifest-hardening", "name: wrong-skill-name", 1
            )
            skill_md.write_text(text, encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("must match folder" in e for e in errors), errors)

    def test_mutation_rejects_profile_exceeding_skill_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            prof_path = hub / "profiles" / "core-minimal.json"
            data = json.loads(prof_path.read_text(encoding="utf-8"))
            data["max_skills"] = 1
            prof_path.write_text(json.dumps(data), encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("exceeds max_skills" in e for e in errors), errors)

    def test_mutation_rejects_unknown_pack_in_profile(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            prof_path = hub / "profiles" / "core-minimal.json"
            data = json.loads(prof_path.read_text(encoding="utf-8"))
            data["packs"].append("nonexistent-pack")
            prof_path.write_text(json.dumps(data), encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("unknown pack 'nonexistent-pack'" in e for e in errors), errors)

    def test_mutation_rejects_invalid_json_in_plugin_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hub = _copy_hub(Path(tmp))
            manifest = hub / "packs" / "process-code-review" / "plugin.json"
            manifest.write_text("{ invalid json", encoding="utf-8")
            errors, _ = validate_hub(hub)
            self.assertTrue(any("Invalid JSON" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
