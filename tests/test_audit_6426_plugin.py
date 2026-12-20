"""Guards for the v6.4.26 plugin/installer audit fixes."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Plugin6426(unittest.TestCase):
    def test_no_dead_write_glob_permission_rules(self):
        for path in (ROOT / ".claude").rglob("*.md"):
            text = path.read_text(encoding="utf-8")
            # v6.4.33: Write is a granted tool now; scoped notation only.
            for m in __import__("re").finditer(r"Write\(([^)]*)\)", text):
                self.assertIn(m.group(1), ("work/**", "output/**"), str(path))
            self.assertNotIn("Glob(", text, str(path))

    def test_mcp_scope_user_and_shadow_warning(self):
        for rel in ("install.sh", "install.ps1", "AGENTS.md"):
            self.assertIn("claude mcp add --scope user", read(rel), rel)
        self.assertIn("shadows", read("install.sh"))
        self.assertIn("shadows", read("install.ps1"))

    def test_agents_skills_namespaced_no_user_claude_md(self):
        self.assertIn("skills: reelforge-claude-code:video-editing",
                      read(".claude/agents/reelforge-editor.md"))
        self.assertIn("skills: reelforge-claude-code:cinema-films",
                      read(".claude/agents/cinema-director.md"))
        for path in (ROOT / ".claude" / "agents").glob("*.md"):
            self.assertNotIn("Read(CLAUDE.md)", path.read_text(encoding="utf-8"),
                             str(path))
        self.assertIn("reelforge-claude-code:reference-analyst",
                      read(".claude/agents/orchestrator.md"))

    def test_windows_git_without_winget_does_not_abort(self):
        ps = read("install.ps1")
        self.assertIn("continuing without Git", ps)
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("Git alone missing must not block", setup)
        self.assertNotIn("-or -not $hasGit) -and -not $hasWinget", setup)

    def test_broken_shim_shadow_diagnosed(self):
        for rel in ("install.ps1", "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("Get-Command $name -All", text, rel)
            self.assertIn("shadows the working", text, rel)

    def test_zprofile_persist_failure_is_incomplete(self):
        # v6.4.28: profile depends on the login shell (zsh/bash/fish).
        sh = read("install.sh")
        self.assertIn("PATH was not persisted to $PROFILE_NAME", sh)
        self.assertGreaterEqual(sh.count("note_incomplete \"PATH was not persisted"), 2)

    def test_onboard_and_voice_consent_not_preapproved(self):
        onboard = read(".claude/commands/onboard.md").splitlines()[2]
        self.assertNotIn("reelforge render", onboard)
        self.assertNotIn("reelforge voice", onboard)
        for path in (ROOT / ".claude").rglob("*.md"):
            self.assertNotIn("reelforge voice:*", path.read_text(encoding="utf-8"),
                             str(path))
        self.assertIn("faster-whisper model",
                      read(".claude/commands/edit-video.md"))

    def test_ffmpeg_capability_remediation(self):
        self.assertIn("brew install ffmpeg", read("install.sh"))
        self.assertIn("winget install Gyan.FFmpeg", read("install.ps1"))

    def test_script_messages_honest(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("is stale (version mismatch", setup)
        self.assertIn("doctor failed above", setup)
        self.assertIn("NOT fully working yet", read("install.sh"))
        self.assertIn("NOT fully working yet", read("install.ps1"))
        render = read("scripts/windows/Render-Example.ps1")
        self.assertIn("NativeCommandError", render)
        self.assertIn('try { & $ffmpegCmd.Source -version', render)


if __name__ == "__main__":
    unittest.main()
