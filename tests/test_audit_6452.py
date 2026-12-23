"""Guards for the 6.4.52 nine-front audit round (2026-12-20)."""
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from reelforge.core import Word, group_words, to_ass  # noqa: E402
from reelforge.voice import validate_consent_manifest  # noqa: E402
from reelforge.ecosystem import catalog  # noqa: E402


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Captions6452(unittest.TestCase):
    def test_pause_breaks_group(self):
        words = [Word("antes", 0.0, 0.4), Word("pausa", 0.5, 0.9),
                 Word("depois", 3.0, 3.4), Word("frase", 3.5, 3.9)]
        groups = group_words(words)
        self.assertEqual([[w.text for w in g] for g in groups],
                         [["antes", "pausa"], ["depois", "frase"]])

    def test_uniform_caption_font_size(self):
        words = [Word("PALAVRALONGA", 0.0, 0.5), Word("OUTRA", 0.6, 1.0),
                 Word("PALAVRA", 1.1, 1.5),
                 Word("curto", 2.0, 2.4)]
        ass = to_ass(words, highlight=False)
        style = next(l for l in ass.splitlines()
                     if l.startswith("Style:"))
        size = int(style.split(",")[2])
        # v6.4.53: never below the 48px legibility floor; the
        # long card wraps at 48 instead of shrinking the file.
        self.assertGreaterEqual(size, 48)
        self.assertLess(size, 64)
        import re as _re
        self.assertTrue(all(int(m) >= 48 for m in
                            _re.findall(r"\\fs(\d+)", ass)))


class Consent6452(unittest.TestCase):
    def test_manifest_caps_and_unc(self):
        base = {"speaker": "Roger", "authorized_by": "Roger",
                "purpose": "educativo", "commercial_use": False,
                "reference_sample": "input/voz.wav"}
        with self.assertRaises(ValueError):
            validate_consent_manifest(
                {**base, "speaker": "x" * 201}, sample="input/voz.wav")
        with self.assertRaises(ValueError):
            validate_consent_manifest(
                {**base, "reference_sample": "//server/share/voz.wav"},
                sample="input/voz.wav")
        with self.assertRaises(ValueError):
            validate_consent_manifest(
                {**base, "purpose": "a\x1b[31mb"},
                sample="input/voz.wav")


class Ecosystem6452(unittest.TestCase):
    def test_clone_no_checkout_and_pin_verify(self):
        for row in catalog():
            self.assertIn("clone --no-checkout", row["install"])
            self.assertIn("rev-parse HEAD", row["install"])
            self.assertIn(row["pinned_commit"], row["install"])


class Surfaces6452(unittest.TestCase):
    def test_installer_urls_match_version(self):
        import re
        version = re.search(r'version = "([\d.]+)"',
                            read("pyproject.toml")).group(1)
        for rel in ("README.md", "README.pt-BR.md", "docs/index.html",
                    "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"):
            for found in re.findall(
                    r"reelforge-claude-code/(v[\d.]+)/install\.",
                    read(rel)):
                self.assertEqual(found, f"v{version}", rel)

    def test_no_mutating_preapproval(self):
        for path in list((ROOT / ".claude/commands").glob("*.md")) + \
                list((ROOT / ".claude/skills").glob("*/SKILL.md")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("allowed-tools:"):
                    for sub in ("render", "broll", "3d", "approval",
                                "transcribe", "extract-audio",
                                "preview", "cinema", "mix", "tracking",
                                "voice plan", "voice consent"):
                        self.assertNotIn(f"reelforge {sub}:", line,
                                         f"{path.name}: {sub}")

    def test_publish_job_no_build_with_oidc(self):
        text = read(".github/workflows/publish.yml")
        self.assertNotIn("${{", "\n".join(
            l for l in text.splitlines() if "run:" in l))
        publish = text.split("publish:", 1)[-1]
        self.assertIn("id-token: write", publish)
        self.assertNotIn("pip install", publish)
        self.assertNotIn("python -m build", publish)

    def test_installer_warns_before_clearing(self):
        sh = read("install.sh")
        for var in ("PIP_NO_DEPS", "PIP_TARGET", "PYTHONHOME",
                    "PYTHONPATH"):
            self.assertIn(var, sh.split("unset PIP_NO_DEPS")[0])
        self.assertIn("GIT_CONFIG_KEY_", sh)

    def test_consent_wording_enforced(self):
        for rel in ("README.md", "README.pt-BR.md", "docs/VOICE.md",
                    "docs/BENCHMARK.md", "docs/index.html"):
            text = read(rel)
            self.assertNotIn("does not verify", text, rel)
            self.assertNotIn("não verifica", text, rel)


class Code6452(unittest.TestCase):
    def test_doctor_no_duplicate_missing(self):
        self.assertNotIn('missing.append("filter_complex")',
                         read("src/reelforge/cli.py"))

    def test_voice_join_whitelists(self):
        self.assertIn('"-format_whitelist", "concat,wav,mp3"',
                      read("src/reelforge/voice.py"))

    def test_cmx_basename_only(self):
        self.assertIn("_src_name", read("src/reelforge/qa.py"))

    def test_bare_prompts_scenes_default_list(self):
        from reelforge.cli import build_parser
        parser = build_parser()
        self.assertEqual(parser.parse_args(["prompts"]).action, "list")
        self.assertEqual(parser.parse_args(["scenes"]).action, "list")


if __name__ == "__main__":
    unittest.main()


class NineFront6452(unittest.TestCase):
    def test_no_writer_preapproval(self):
        writers = ("plan", "captions", "title", "studio", "kinetic",
                   "motion", "qa", "retakes", "cover", "seo", "export")
        for path in list((ROOT / ".claude/commands").glob("*.md")) + \
                list((ROOT / ".claude/skills").glob("*/SKILL.md")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.startswith("allowed-tools:"):
                    for sub in writers:
                        self.assertNotIn(f"reelforge {sub}:", line,
                                         f"{path.name}: {sub}")

    def test_ecosystem_windows_no_andand(self):
        for row in catalog():
            self.assertNotIn("&&", row["install_windows"])
            self.assertIn("LASTEXITCODE", row["install_windows"])
            self.assertEqual(len(row["install_commands"]), 5)
            self.assertIn(row["pinned_commit"],
                          " ".join(row["install_commands"]))

    def test_consent_bound_to_content(self):
        import tempfile
        from reelforge.voice import consent_manifest
        with tempfile.TemporaryDirectory() as tmp:
            sample = pathlib.Path(tmp) / "voz.wav"
            sample.write_bytes(b"PERSON-A")
            manifest = consent_manifest(
                speaker="A", owner="A", purpose="x",
                sample=str(sample))
            self.assertEqual(len(manifest["sample_sha256"]), 64)
            validate_consent_manifest(manifest, sample=str(sample))
            sample.write_bytes(b"PERSON-B-DIFFERENT-VOICE")
            with self.assertRaises(ValueError):
                validate_consent_manifest(manifest, sample=str(sample))
            legacy = {k: v for k, v in manifest.items()
                      if k != "sample_sha256"}
            with self.assertRaises(ValueError):
                validate_consent_manifest(legacy, sample=str(sample))
            expired = {**manifest,
                       "expires_at": "2020-01-01T00:00:00+00:00"}
            with self.assertRaises(ValueError):
                validate_consent_manifest(expired, sample=str(sample))

    def test_adelay_all_channels(self):
        self.assertIn("adelay=delays={delay_ms}:all=1",
                      read("src/reelforge/audio_mix.py"))

    def test_three_csp_pinned_and_junction(self):
        src = read("src/reelforge/three_d.py")
        self.assertIn("https://unpkg.com/three@0.160.0/;", src)
        self.assertNotIn("script-src 'unsafe-inline' https://unpkg.com;",
                         src)
        self.assertIn("FILE_ATTRIBUTE_REPARSE_POINT", src)
        self.assertIn("symlinked_components", src)

    def test_cinema_duration_and_broll_prompt(self):
        cli = read("src/reelforge/cli.py")
        self.assertIn('_total = float(plan.get("duration", 0))', cli)
        self.assertIn("Seconds PER SCENE", cli)
        for rel in ("src/reelforge/prompts_extra.py",
                    "docs/PROMPT-BANK.md", "docs/index.html"):
            self.assertIn("broll plan --catalog work/catalog.json "
                          "--transcript work/transcript.json", read(rel),
                          rel)

    def test_voice_setup_output_link_and_literal(self):
        from reelforge.voice import provider_plan
        plan = provider_plan(
            "xtts", sample="v.wav", script="Oi.",
            output="output[1]/voice.wav")
        windows = "\n".join(plan["setup_commands_by_platform"]["windows"])
        posix = "\n".join(plan["setup_commands_by_platform"]["posix"])
        self.assertIn("[IO.Directory]::CreateDirectory('output[1]')",
                      windows)
        self.assertIn("output folder is a symlink/junction", windows)
        self.assertIn("[ -L 'output[1]' ]", posix)
        self.assertIn("[ -L 'output[1]/voice.wav' ]", posix)

    def test_qa_command_approval_step(self):
        qa = read(".claude/commands/qa.md")
        self.assertIn("reelforge approval --source", qa)
        skill = read(".claude/skills/cinema-films/SKILL.md")
        self.assertIn("Bash(reelforge cinema templates)", skill)
