"""Guards for the v6.4.26 docs audit round.

Classes of error locked here:
- FLOW mixing the two Codex routes: the repo-clone route must say
  pip install + reopen + doctor (and no global MCP/copies), while the
  own-project route is the one with global MCP registration + copies;
- the Mac clone quickstart telling the user to run the namespaced
  plugin command before any plugin was installed;
- clean-machine quickstarts starting with `git clone` (impossible
  without Git) instead of the remote one-command installer, and
  assuming input/work/output folders that a fresh clone may not have;
- the Codex own-project route telling the user to copy AGENTS.md /
  CLAUDE.md "from the clone" without giving the raw GitHub source;
- the README opening Install with bare pip instead of the
  clean-machine-installer vs already-have-Python/FFmpeg bifurcation;
- the Windows guide omitting Git, a hard prerequisite of the plugin
  marketplace route, and the install.ps1-first order on clean machines;
- CLAUDE.md implying the orchestrator/agents/hook exist in Codex;
- the prompt bank's install check telling the agent to run the
  installer as a "check" (the installer really installs);
- the Studio full-render sequence burning in a captions.ass it never
  generated, running approval after the renders, and not declaring
  its prerequisites.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_AGENTS = ("https://raw.githubusercontent.com/rogerpimenteladv/"
              "reelforge-claude-code/main/AGENTS.md")
RAW_CLAUDE = ("https://raw.githubusercontent.com/rogerpimenteladv/"
              "reelforge-claude-code/main/CLAUDE.md")


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def norm(text):
    return re.sub(r"\s+", " ", text)


def section(text, start, end=None):
    i = text.index(start)
    j = text.index(end, i) if end else len(text)
    return text[i:j]


class FlowCodexRoutesTest(unittest.TestCase):
    def test_clone_route_pip_reopen_doctor_no_global(self):
        flow = read("docs/FLOW.md")
        clone = norm(section(flow, "route A — repo clone",
                             "route B — your own project"))
        self.assertIn("no** global MCP registration", clone)
        self.assertIn("**no** copied files", clone)
        self.assertIn("pip install reelforge-claude-code", clone)
        self.assertIn("reopen Codex Desktop", clone)
        self.assertIn("reelforge doctor", clone)

    def test_own_project_route_global_mcp_and_raw_copies(self):
        flow = read("docs/FLOW.md")
        own = norm(section(flow, "route B — your own project",
                           "## Step 1"))
        self.assertIn("codex mcp add reelforge", own)
        self.assertIn(RAW_AGENTS, own)
        self.assertIn(RAW_CLAUDE, own)
        self.assertIn("reopen Codex Desktop", own)
        self.assertIn("reelforge doctor", own)


class MacQuickstartShortCommandTest(unittest.TestCase):
    def test_mac_clone_uses_short_edit_video(self):
        for rel, head, tail in (
                ("README.md", "## Quick start (Mac)", "## Transcription"),
                ("README.pt-BR.md", "## Começo rápido (Mac)",
                 "## Transcrição")):
            mac = section(read(rel), head, tail)
            self.assertIn("`/edit-video`", mac, rel)
            # The namespaced form may only appear qualified as
            # post-plugin-install, never as the instruction itself.
            for m in re.finditer(r"/reelforge-claude-code:edit-video", mac):
                window = norm(mac[max(0, m.start() - 160):m.start() + 200])
                self.assertTrue(
                    "only exists after installing the plugin" in window
                    or "só existe depois de instalar o" in window,
                    f"{rel}: unqualified namespaced command: {window!r}")


class CleanMachineQuickstartTest(unittest.TestCase):
    def test_remote_installer_before_clone_and_mkdir(self):
        cases = (
            ("README.md", "## Quick start (Windows)", "## Quick start (Mac)",
             "irm https://raw.githubusercontent.com/rogerpimenteladv/"
             "reelforge-claude-code/v6.4.66/install.ps1 | iex",
             "New-Item -ItemType Directory -Force input, work, output"),
            ("README.md", "## Quick start (Mac)", "## Transcription",
             "curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/"
             "reelforge-claude-code/v6.4.66/install.sh | env -u BASH_ENV -u ENV bash",
             "mkdir -p input work output"),
            ("README.pt-BR.md", "## Começo rápido (Windows)",
             "## Começo rápido (Mac)",
             "irm https://raw.githubusercontent.com/rogerpimenteladv/"
             "reelforge-claude-code/v6.4.66/install.ps1 | iex",
             "New-Item -ItemType Directory -Force input, work, output"),
            ("README.pt-BR.md", "## Começo rápido (Mac)",
             "## Transcrição",
             "curl -fsSL https://raw.githubusercontent.com/rogerpimenteladv/"
             "reelforge-claude-code/v6.4.66/install.sh | env -u BASH_ENV -u ENV bash",
             "mkdir -p input work output"),
        )
        for rel, head, tail, installer, mkdir in cases:
            quick = section(read(rel), head, tail)
            self.assertIn(installer, quick, rel)
            self.assertLess(quick.index(installer),
                            quick.index("\ngit clone https://"), rel)
            self.assertIn(mkdir, quick, rel)


class CodexRawSourceTest(unittest.TestCase):
    def test_raw_urls_where_own_project_route_is_described(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/FLOW.md",
                    "CLAUDE.md"):
            text = read(rel)
            self.assertIn(RAW_AGENTS, text, rel)
            self.assertIn(RAW_CLAUDE, text, rel)


class ReadmeInstallBifurcationTest(unittest.TestCase):
    def test_bifurcation_opens_install_before_pip(self):
        en = section(read("README.md"), "## Install", "## Codex Desktop")
        self.assertIn("Pick your branch first", en)
        self.assertIn("**Clean machine**", en)
        self.assertIn("**Already have Python 3.11+ and FFmpeg**", en)
        self.assertLess(en.index("Clean machine"),
                        en.index("pip install reelforge-claude-code"))
        pt = section(read("README.pt-BR.md"), "## Instalação",
                     "## Motor cinema")
        self.assertIn("Escolha primeiro o seu ramo", pt)
        self.assertIn("**Máquina limpa**", pt)
        self.assertIn("**Já tem Python 3.11+ e FFmpeg**", pt)
        self.assertLess(pt.index("Máquina limpa"),
                        pt.index("pip install reelforge-claude-code"))


class WindowsGuideGitTest(unittest.TestCase):
    def test_git_prerequisite_and_installer_first(self):
        guide = norm(read("docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"))
        self.assertIn("You need Git, Python 3.11+ and FFmpeg", guide)
        self.assertIn("Git is a hard prerequisite", guide)
        # Installer URL is pinned to the release tag (supply-chain
        # audit 6.4.52), never the mutable main branch.
        import re
        self.assertRegex(
            guide,
            r"irm https://raw\.githubusercontent\.com/"
            r"rogerpimenteladv/reelforge-claude-code/v\d+\.\d+\.\d+/"
            r"install\.ps1 \| iex")
        self.assertIn("Git must already be installed", guide)


class ClaudeOrchestratorScopeTest(unittest.TestCase):
    def test_orchestrator_claude_only_codex_via_agents_mcp(self):
        claude = norm(read("CLAUDE.md"))
        self.assertIn("orchestrator agent owns fan-out + QA loop", claude)
        self.assertIn("Claude Code plugin components only", claude)
        self.assertIn("Codex Desktop runs the same sequence", claude)
        self.assertIn("via `AGENTS.md` + the MCP server, without agents, "
                      "hook, skills or slash commands", claude)


class PromptBankCheckTest(unittest.TestCase):
    def test_check_is_manual_never_runs_installer(self):
        for rel in ("src/reelforge/prompts.py", "docs/PROMPT-BANK.md"):
            text = norm(read(rel))
            self.assertIn("só verificações manuais, sem instalar nada",
                          text, rel)
            self.assertIn("git --version", text, rel)
            self.assertIn("ffmpeg -version", text, rel)
            self.assertIn("Não rode install.ps1 nem install.sh nessa "
                          "etapa de check", text, rel)
            self.assertNotIn("primeiro o check sem instalar", text, rel)


class StudioSequenceTest(unittest.TestCase):
    def test_prerequisites_declared(self):
        studio = norm(read("docs/STUDIO.md"))
        self.assertIn("Prerequisites (declare/check them", studio)
        self.assertIn("reelforge doctor` green", studio)
        self.assertIn("work/transcript.json` holds word-level timings",
                      studio)
        self.assertIn("work/edl.json` is the edit plan", studio)

    def test_captions_and_approval_before_renders(self):
        studio = read("docs/STUDIO.md")
        seq = section(studio, "## Full studio render")
        captions = seq.index("reelforge captions work/transcript.json")
        approval = seq.index("reelforge approval")
        render = seq.index("reelforge render input/source.mp4")
        broll_render = seq.index("reelforge broll render")
        self.assertLess(captions, render)
        self.assertLess(approval, render)
        self.assertLess(approval, broll_render)
        self.assertIn("get approval before rendering", norm(seq))


if __name__ == "__main__":
    unittest.main()
