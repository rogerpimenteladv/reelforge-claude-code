"""Guards for the v6.4.22 docs audit round.

Classes of error locked here:
- a pyproject optional extra that the user-facing docs never mention;
- the Codex global route telling users to copy AGENTS.md while AGENTS.md
  itself points at a CLAUDE.md that was not copied (and relative doc
  paths that break outside the clone);
- privacy claims ("media never leaves the machine") with no qualifier
  that the agent app's provider processes whatever is shared/read in
  the session;
- "surpass" claims with no "never guaranteed" (or explicit non-claim)
  qualifier nearby;
- smoke-test claims that imply CI renders paths CI never renders;
- bare-pip instructions with no PATH / PEP 668 warning, and an install
  flow whose pip branch never closes (plugin for Claude Code,
  AGENTS.md+CLAUDE.md+MCP for Codex);
- installer descriptions that omit Git;
- Claude-only residue in app-neutral surfaces, incomplete documented
  commands, and EN/PT-BR README parity drift.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE = {"CHANGELOG.md", "docs/AUDIT-LOOP.md", "docs/PROMPT-BANK.md"}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def norm(text):
    return re.sub(r"\s+", " ", text)


def md_files():
    out = []
    for p in sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").glob("*.md")):
        rel = p.relative_to(ROOT).as_posix()
        if rel not in EXCLUDE:
            out.append((rel, p.read_text(encoding="utf-8")))
    return out


PRIVACY_QUALIFIERS = (
    "agent provider sees nothing",
    "provedor do agente não veja nada",
)
PRIVACY_CLAIMS = (
    "never leaves the machine",
    "nunca sai da máquina",
    "nothing leaves the machine",
    "media stays local",
    "stays on the machine",
    "no uploads by default",
    "everything runs locally",
    "100% on-device",
)


class TestExtrasDocumented(unittest.TestCase):
    def test_every_pyproject_extra_is_cited_in_docs(self):
        pyproject = read("pyproject.toml")
        section = pyproject.split("[project.optional-dependencies]")[1]
        section = re.split(r"\n\[", section)[0]
        extras = re.findall(r"^(\w[\w-]*)\s*=", section, re.M)
        self.assertTrue(extras, "no optional-dependencies parsed")
        docs = "\n".join(t for _, t in md_files())
        for extra in extras:
            self.assertIn(f"[{extra}]", docs, f"extra [{extra}] undocumented")

    def test_tracking_extra_in_readmes_tracking_and_comparison(self):
        for rel in ("README.md", "README.pt-BR.md",
                    "docs/TRACKING-AUDIO.md", "docs/COMPARISON.md"):
            self.assertIn("[tracking]", read(rel), rel)
            self.assertIn("opencv", read(rel).lower(), rel)
        # COMPARISON must not claim faster-whisper is the only optional dep.
        self.assertNotIn("optional faster-whisper\n  only",
                         read("docs/COMPARISON.md"))


class TestCodexGlobalRoute(unittest.TestCase):
    SURFACES = ("README.md", "README.pt-BR.md", "docs/FLOW.md",
                "docs/ECOSYSTEM.md", "docs/WORKFLOWS.md")

    def test_global_route_copies_agents_and_claude(self):
        for rel in self.SURFACES:
            text = norm(read(rel))
            idx = text.find("codex mcp add reelforge")
            self.assertGreaterEqual(idx, 0, rel)
            window = text[idx:idx + 600]
            self.assertIn("AGENTS.md", window, rel)
            self.assertIn("CLAUDE.md", window,
                          f"{rel}: global route copies AGENTS.md but not "
                          "the CLAUDE.md it points to")

    def test_agents_md_self_sufficient_outside_clone(self):
        agents = read("AGENTS.md")
        for target in ("CLAUDE.md", "docs/FLOW.md", "docs/WORKFLOWS.md"):
            self.assertIn(
                "https://github.com/rogerpimenteladv/reelforge-claude-code"
                f"/blob/main/{target}", agents, target)
        # No bare relative doc references that break when copied out.
        self.assertNotIn("sequence: docs/", agents)
        self.assertNotIn("connectors: docs/", agents)


class TestPrivacyAndSurpassQualifiers(unittest.TestCase):
    def test_privacy_claims_carry_agent_provider_qualifier(self):
        for rel, text in md_files():
            flat = norm(text).lower()
            for claim in PRIVACY_CLAIMS:
                if claim in flat:
                    self.assertTrue(
                        any(q in flat for q in PRIVACY_QUALIFIERS),
                        f"{rel}: privacy claim {claim!r} without the "
                        "agent-provider qualifier")

    def test_surpass_claims_never_guaranteed_nearby(self):
        ok = ("never guaranteed", "nunca garantid", "do not claim",
              "does not claim", "não alegamos")
        for rel, text in md_files():
            flat = norm(text).lower()
            for m in re.finditer(r"surpass|superar", flat):
                window = flat[max(0, m.start() - 260):m.end() + 260]
                self.assertTrue(
                    any(q in window for q in ok),
                    f"{rel}: unqualified surpass claim near "
                    f"{flat[m.start():m.start() + 60]!r}")


class TestHonestSmokeClaims(unittest.TestCase):
    def test_readmes_scope_ci_and_manual_smokes(self):
        for rel, manual in (("README.md", "manual render smokes"),
                            ("README.pt-BR.md", "smoke tests manuais")):
            flat = norm(read(rel))
            self.assertIn("2026-12-16", flat, rel)
            self.assertIn(manual, flat, rel)
            self.assertIn("Ubuntu", flat, rel)
        # The old claim implied CI rendered all of these end to end.
        self.assertNotIn("plus real FFmpeg render smoke tests, including",
                         norm(read("README.md")))


class TestPipRouteAndFlowBranch(unittest.TestCase):
    def test_pip_path_and_pep668_warnings(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/FLOW.md"):
            flat = norm(read(rel))
            self.assertIn("PEP 668", flat, rel)
            self.assertIn("externally-managed", flat, rel)
            self.assertIn("PATH", flat, rel)
            self.assertIn("pipx", flat, rel)

    def test_flow_pip_branch_closes_for_both_apps(self):
        flat = norm(read("docs/FLOW.md"))
        self.assertIn("raw.githubusercontent.com/rogerpimenteladv/reelforge-claude-code/main/AGENTS.md", flat)
        self.assertIn("/plugin install", flat)
        self.assertIn("AGENTS.md`/`CLAUDE.md`", flat)


class TestInstallerDescriptionsIncludeGit(unittest.TestCase):
    def test_no_installer_description_omits_git(self):
        bad = (
            "installs FFmpeg via winget if missing",
            "installs FFmpeg/Python 3.11+ via brew if missing",
            "instala o FFmpeg via winget se faltar",
            "instala FFmpeg/Python 3.11+ via brew se faltarem",
            "both check/install Python 3.11+ and FFmpeg",
            "verifica ou instala Python 3.11+ e FFmpeg via winget",
            "brew installs FFmpeg/Python 3.11+ if missing",
            "brew instala Python 3.11+/FFmpeg se faltarem",
        )
        for rel, text in md_files():
            for phrase in bad:
                self.assertNotIn(phrase, norm(text), f"{rel}: {phrase}")


class TestAppNeutralAndParity(unittest.TestCase):
    def test_hero_says_the_agent(self):
        self.assertIn("the agent runs a", norm(read("README.md")))
        self.assertIn("o agente roda um", norm(read("README.pt-BR.md")))
        self.assertNotIn("Claude runs a deterministic",
                         norm(read("README.md")))

    def test_cinema_and_flow_steps_app_neutral(self):
        self.assertIn("Claude Code Desktop or Codex Desktop",
                      norm(read("docs/CINEMA.md")))
        flow = norm(read("docs/FLOW.md"))
        # Mode-1 steps 3 and 4 must name the Codex path too.
        self.assertGreaterEqual(flow.count("in Codex, the same steps"), 2)

    def test_voice_openvoice_command_complete(self):
        flat = norm(read("docs/VOICE.md"))
        self.assertIn("reelforge voice plan --provider openvoice --purpose \"conteúdo educativo\" "
                      "--sample input/voz.wav --consent work/consent.json --script work/roteiro.txt",
                      flat)

    def test_pt_br_parity_badges_layout_and_en_cinema_link(self):
        pt = read("README.pt-BR.md")
        for badge in ("actions/workflows/ci.yml/badge.svg",
                      "License-MIT", "Python-3.11", "pypi/v/"):
            self.assertIn(badge, pt, badge)
        self.assertIn("studio plan de exemplo", pt)
        self.assertIn("STUDIO, VOICE", pt)
        en_head = read("README.md").split("## Install")[0]
        self.assertIn("docs/CINEMA.md", en_head)


if __name__ == "__main__":
    unittest.main()
