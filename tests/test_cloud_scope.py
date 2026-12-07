#!/usr/bin/env python3
"""Validate the HarnessRouter plugin's Cloud-only scope and automatic routing metadata."""

import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "harnessrouter"
SKILL_ROOT = PLUGIN / "skills" / "harnessrouter"


class CloudScopeTest(unittest.TestCase):
    def test_versions_are_synchronized(self):
        version = (SKILL_ROOT / "VERSION").read_text().strip()
        codex = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text())
        claude = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        cursor = json.loads((ROOT / ".cursor-plugin" / "marketplace.json").read_text())
        portable = json.loads((PLUGIN / "plugin.json").read_text())
        self.assertEqual(version, "0.3.0-dev.2")
        self.assertEqual(portable["version"], version)
        self.assertEqual(codex["version"], version)
        self.assertEqual(claude["version"], version)
        self.assertEqual(marketplace["plugins"][0]["version"], version)
        self.assertEqual(cursor["plugins"][0]["version"], version)

    def test_portable_plugin_structure(self):
        portable = json.loads((PLUGIN / "plugin.json").read_text())
        self.assertEqual(portable["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertEqual(portable["name"], "harnessrouter")
        self.assertTrue((SKILL_ROOT / "SKILL.md").is_file())
        self.assertTrue((PLUGIN / ".codex-plugin" / "plugin.json").is_file())
        self.assertTrue((PLUGIN / ".claude-plugin" / "plugin.json").is_file())

    def test_implicit_trigger_covers_both_agentic_jobs(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        openai = (SKILL_ROOT / "agents" / "openai.yaml").read_text()
        codex = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text())
        frontmatter = skill.split("---", 2)[1].lower()
        self.assertIn("build new agents and agentic features", frontmatter)
        self.assertIn("migrate existing agents", frontmatter)
        self.assertIn("even when they do not mention harnessrouter", frontmatter)
        self.assertIn("allow_implicit_invocation: true", openai)
        self.assertTrue(all("HarnessRouter Cloud" in prompt for prompt in codex["interface"]["defaultPrompt"]))

    def test_exactly_two_product_paths_are_discoverable(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        self.assertIn("**Build from scratch:**", skill)
        self.assertIn("**Migrate an existing feature:**", skill)
        self.assertIn("references/build-feature.md", skill)
        self.assertIn("references/migrate-runtime.md", skill)
        self.assertFalse((SKILL_ROOT / "references" / "setup-local.md").exists())
        self.assertFalse((SKILL_ROOT / "references" / "import-local-agent.md").exists())

    def test_onboarding_has_no_local_product_deployment(self):
        surfaces = "\n".join(
            [
                (ROOT / "README.md").read_text(),
                (SKILL_ROOT / "SKILL.md").read_text(),
                (SKILL_ROOT / "references" / "build-feature.md").read_text(),
                (SKILL_ROOT / "references" / "migrate-runtime.md").read_text(),
            ]
        ).lower()
        for forbidden in ["docker run", "new local ce", "setup-local.md", "import-local-agent.md"]:
            self.assertNotIn(forbidden, surfaces)
        self.assertIn("always cloud", surfaces)
        self.assertIn("never substitute a local harnessrouter deployment", surfaces)

    def test_self_hosted_memory_is_a_path_not_a_pitch(self):
        guide = (SKILL_ROOT / "references" / "self-hosted-memory.md").read_text()
        self.assertIn("already runs their own HarnessRouter server", guide)
        self.assertIn("never suggest self-hosting", guide)
        self.assertLess(len(guide.splitlines()), 40)
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        self.assertIn("do not offer Docker, Community Edition, self-hosting", " ".join(skill.split()))
        self.assertIn("Only when the user already runs their own HarnessRouter server", skill)

    def test_memory_guidance_names_no_internal_systems(self):
        """Cloud memory is "HarnessRouter memory"; its internals and switches stay out of the Skill."""
        forbidden = re.compile(r"contextual ?graph|HR_MEMORY_ENGINE|vault", re.I)
        failures = [f"{p.relative_to(SKILL_ROOT)}:{n}" for p in SKILL_ROOT.rglob("*")
                    if p.suffix in (".md", ".py", ".ts") and "LICENSES" not in p.parts
                    for n, line in enumerate(p.read_text().splitlines(), 1) if forbidden.search(line)]
        self.assertEqual(failures, [])

    def test_the_preflight_is_documented_where_a_team_goes_live(self):
        # A team found its live site silent only when a visitor asked a question: the page loaded, the
        # agent behind it was refused. The preflight names the three causes; the reference must say to run it.
        sec = (SKILL_ROOT / "references" / "security-and-testing.md").read_text()
        self.assertIn("python3 scripts/check_contract.py --harness", sec)
        for blocked in ("connection_unavailable", "refused_before_api_http_", "harness_not_found", "harness_model_unavailable"):
            self.assertIn(f"`{blocked}", sec)

    def test_the_stream_reference_names_the_keepalive_comment(self):
        # The server sends ": keepalive" after 15 s of silence; the reference said the stream held
        # only data: frames, so a builder who saw no heartbeat asked for one that already exists.
        runtime = (SKILL_ROOT / "references" / "runtime-integration.md").read_text()
        self.assertIn("`: keepalive`", runtime)
        self.assertNotIn("made only of `data:` frames", runtime)

    def test_the_file_list_can_be_held_to_one_folder(self):
        # A product whose agent writes to out/ read the whole working directory to find its files;
        # the list takes ?prefix=, and the reference has to say how it reads and what it refuses.
        api = (SKILL_ROOT / "references" / "api-reference.md").read_text()
        files = (SKILL_ROOT / "references" / "files-artifacts-and-rendering.md").read_text()
        self.assertIn("`?prefix=out/` lists only the files in that folder and below it", api)
        self.assertIn("(`outline.md`) is not in it", api)
        self.assertIn("422\n`invalid_request`, `param: \"prefix\"`", api)
        self.assertIn("`?prefix=site/`", files)

    def test_session_totals_and_latest_task_fields_are_told_apart(self):
        # A team reconciling its records found spend_usd summed over the session while elapsed was
        # the latest task's only; the examples show them side by side, so the reference has to say so.
        api = (SKILL_ROOT / "references" / "api-reference.md").read_text()
        self.assertIn("`spend_usd` and `usage` are the session's totals across all its tasks", api)
        self.assertIn("`elapsed` is\nthe latest task's seconds only", api)
        self.assertIn("the cost is unknown,\nnot zero", api)

    def test_per_task_reasoning_and_session_share_are_documented(self):
        # Builders read the Skill, not the protocol: a team that found reasoning_effort only on the
        # Harness concluded it could not be set per task, and one that wanted a run link to paste
        # into a report did not know a session can be shared. Both are served; both must be listed.
        api = (SKILL_ROOT / "references" / "api-reference.md").read_text()
        self.assertIn('| `reasoning` | optional | `{"effort": "<level>"}`', api)
        self.assertIn("It wins over the Harness's `reasoning_effort`", api)
        self.assertIn("### POST /v1/sessions/{session_id}/share", api)
        self.assertIn('`{"enabled": false}` takes it back', api)
        self.assertIn("every file in the session's working directory", api)

    def test_nextjs_key_file_is_kept_out_of_the_server_build(self):
        # Next.js copies the files a server route reads into its build output. Measured on 16.4.6:
        # the Skill's loader and the template's loadApiKey both put .env.harnessrouter, key and all,
        # into .next/standalone with Turbopack and with webpack, until next.config excluded it.
        # A turbopackIgnore comment alone stopped Turbopack but not webpack, so the exclusion is
        # what the reference has to keep.
        key_setup = (SKILL_ROOT / "references" / "key-setup.md").read_text()
        self.assertIn("outputFileTracingExcludes: { '*': ['./.env.harnessrouter'] }", key_setup)
        self.assertIn("grep -rl env.harnessrouter .next --include='*.nft.json'", key_setup)
        acceptance = (SKILL_ROOT / "references" / "security-and-testing.md").read_text()
        self.assertIn(".next/**/*.nft.json", acceptance)

    def test_codes_a_client_branches_on_are_documented(self):
        # A client that cannot find a code in the reference falls back to matching the message,
        # and breaks the day the wording changes. Each code here is one the service sends for a
        # task that is refused, stops early or fails; removing one from the reference fails this.
        api = (SKILL_ROOT / "references" / "api-reference.md").read_text()
        refused = {"no_credit": "402", "no_key": "402", "cost_cap": "402", "one_at_a_time": "429"}
        for code, status in refused.items():
            self.assertTrue(re.search(rf"\| {status} \| `{code}` \|", api), f"{status} {code} is missing from the error table")
        for reason in ("max_steps", "timeout", "cost_cap", "cost_cap_unread", "balance_exhausted", "plan_time_limit"):
            self.assertTrue(re.search(rf"\| `{reason}` \|", api), f"incomplete reason {reason} is missing")
        for code in ("provider_error", "harness_unavailable", "turn_failed"):
            self.assertTrue(re.search(rf"\| `{code}` \|", api), f"failed error.code {code} is missing")
        retryable = {"provider_key_refused": "false", "provider_model_refused": "false",
                     "provider_quota_exhausted": "false", "provider_rate_limited": "true"}
        for reason, flag in retryable.items():
            self.assertTrue(re.search(rf"\| `{reason}` \| `{flag}` \|", api), f"{reason} must say retryable {flag}")
        runtime = (SKILL_ROOT / "references" / "runtime-integration.md").read_text()
        self.assertIn("error.detail.retryable", runtime)
        self.assertIn('"Why a task ended"', runtime)

    def test_skill_relative_markdown_links_resolve(self):
        markdown_files = [SKILL_ROOT / "SKILL.md", *sorted((SKILL_ROOT / "references").glob("*.md"))]
        failures = []
        for source in markdown_files:
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", source.read_text()):
                if "://" in target or target.startswith("#"):
                    continue
                path = (source.parent / target.split("#", 1)[0]).resolve()
                if not path.exists():
                    failures.append(f"{source.name}: {target}")
        self.assertEqual(failures, [])

    def test_skill_is_self_contained(self):
        """No workflow step may depend on a harnessrouter.ai page; only the API host is called."""
        texts = [p for p in SKILL_ROOT.rglob("*") if p.suffix in (".md", ".py", ".ts") and "LICENSES" not in p.parts]
        failures = []
        for path in texts:
            for n, line in enumerate(path.read_text().splitlines(), 1):
                for url in re.findall(r"https?://[^\s)'\"`>]+", line):
                    host = re.sub(r"^https?://", "", url).split("/")[0]
                    if host.endswith("harnessrouter.ai") and host != "api.harnessrouter.ai" and "further reading" not in line.lower():
                        failures.append(f"{path.relative_to(SKILL_ROOT)}:{n}: {url}")
                if re.search(r"(?<![`/])llms\.txt|/docs/", line) and "do not fetch" not in line.lower():
                    failures.append(f"{path.relative_to(SKILL_ROOT)}:{n}: docs reference")
        self.assertEqual(failures, [])

    def test_skill_md_is_short_and_links_every_reference_directly(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        self.assertLess(len(skill.encode()), 9000)
        for ref in sorted((SKILL_ROOT / "references").glob("*.md")):
            self.assertIn(f"references/{ref.name}", skill, ref.name)
        for code in ["scripts/check_contract.py", "scripts/key_setup.py", "templates/node/", "templates/python/"]:
            self.assertIn(code, skill)
        self.assertFalse((SKILL_ROOT / "scripts" / "discover_interface.py").exists())

    def test_every_skill_file_has_license_coverage(self):
        skill_map = (SKILL_ROOT / "LICENSING.md").read_text()
        failures = []
        for path in sorted(SKILL_ROOT.rglob("*")):
            rel = path.relative_to(SKILL_ROOT).as_posix()
            if path.is_dir() or rel.startswith("LICENSES/") or "__pycache__" in rel or path.name == ".DS_Store":
                continue
            if rel in ("LICENSE", "LICENSING.md", "NOTICE.md"):
                continue
            if f"`{rel}`" not in skill_map:
                failures.append(rel)
        self.assertEqual(failures, [])


if __name__ == "__main__":
    unittest.main()
