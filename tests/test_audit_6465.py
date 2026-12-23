"""Loop guards v6.4.65 (9-front fan-out over 6.4.64).

Dashboard embedded prompts had drifted from prompts.py (guard
already existed, now satisfied by regenerating the array);
publication/CI/journey found main at 6.4.64 with CI #114 red only
from macOS runners never acquired and no release/PyPI 6.4.64.
Code: audio_mix backslash sfx_dir on POSIX, surrogate cue label,
uncapped error echoes in six modules, NaN/Infinity + giant-int
JSON, scenes sub-ms duration, benchmark counted-zero. Security:
ecosystem git commands clear inherited GIT_* and clone https-only
with no template/hooks/credential helper; relative read/write
refuse a cwd link to UNC. Plugin: redaction newline split, PS4
one-liner, UNC PATH entries dropped, printed-command quoting,
hook nounset, build/temp env denylist.
"""
import json
import os
import pathlib
import re
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def read(*parts):
    return (ROOT.joinpath(*parts)).read_text(encoding="utf-8")


class Code6465(unittest.TestCase):
    def test_sfx_dir_backslash_posix(self):
        from reelforge.audio_mix import _cue_path
        got = _cue_path("a\\b", "whoosh")
        if os.name == "nt":
            self.assertEqual(got, "a/b/whoosh.wav")
        else:
            self.assertEqual(got, "a\\b/whoosh.wav")

    def test_cue_label_surrogate_stripped(self):
        from reelforge.audio_mix import cue_sheet_from_studio
        plan = {"scenes": [{"start": 0.0, "index": 0,
                            "sfx": "pop \ud800"}]}
        cues = cue_sheet_from_studio(plan)
        self.assertEqual(len(cues), 1)
        cues[0]["label"].encode("utf-8")  # must not raise
        self.assertNotIn("\ud800", cues[0]["label"])

    def test_error_echoes_capped(self):
        for rel in ("audio_mix", "cinema", "studio", "styles",
                    "scenes", "distribute"):
            src = read("src", "reelforge", rel + ".py")
            self.assertNotIn("!r}", src, rel)
        from reelforge.audio_mix import cue_sheet_from_studio
        big = {"scenes": [{"blob": "x" * 100000}]}
        with self.assertRaises(ValueError) as ctx:
            cue_sheet_from_studio(big)
        self.assertLess(len(str(ctx.exception)), 300)

    def test_json_constants_and_giant_int_named(self):
        from reelforge.cli import _load_json
        from reelforge.core import load_words
        with tempfile.TemporaryDirectory() as td:
            for name, body in (("nan.json", '{"a": NaN}'),
                               ("inf.json", '{"a": Infinity}'),
                               ("big.json", '{"a": ' + "9" * 5000 + "}")):
                path = pathlib.Path(td) / name
                path.write_text(body, encoding="utf-8")
                with self.assertRaises(ValueError) as ctx:
                    _load_json(path, "plan")
                self.assertIn(name, str(ctx.exception))
            words = pathlib.Path(td) / "words.json"
            words.write_text('{"words": [{"word": "a", "start": NaN,'
                             ' "end": 1}]}', encoding="utf-8")
            with self.assertRaises(ValueError) as ctx:
                load_words(words)
            self.assertIn("words.json", str(ctx.exception))

    def test_scene_preview_duration_floor(self):
        from reelforge.scenes import scene_library, scene_preview_html
        scene = dict(scene_library()[0])
        scene["duration"] = 4e-7
        html = scene_preview_html(scene)
        self.assertIn("t/0.001000", html)
        self.assertNotIn("t/0.000000", html)

    def test_benchmark_counted_zero_not_na(self):
        src = read("src", "reelforge", "benchmark.py")
        self.assertIn('row["prompt_library"] is not None', src)


class Security6465(unittest.TestCase):
    def test_ecosystem_git_env_hygiene(self):
        from reelforge.ecosystem import catalog
        for row in catalog():
            for key in ("install_commands",):
                for cmd in row[key][1:]:
                    self.assertIn("unset GIT_EXEC_PATH", cmd)
                    self.assertIn("GIT_CONFIG_KEY_$_rf_i", cmd)
                    self.assertIn("GIT_TERMINAL_PROMPT=0 exec git", cmd)
            for key in ("install_posix", "install"):
                self.assertIn("unset GIT_EXEC_PATH", row[key])
                self.assertIn("-c protocol.allow=never", row[key])
                self.assertIn("-c protocol.https.allow=always", row[key])
                self.assertIn("--template=", row[key])
            win = row["install_windows"]
            self.assertIn("Remove-Item Env:GIT_EXEC_PATH", win)
            self.assertIn("GIT_CONFIG_KEY_$rf_i", win)
            self.assertIn("-c protocol.allow=never", win)
            self.assertNotIn("&&", win)
            self.assertIn("GIT_*", row["install_note"])

    def test_relative_read_write_refuse_network_link(self):
        src = read("src", "reelforge", "core.py")
        self.assertIn("refuse_network_link(text, label=label)", src)
        self.assertIn('refuse_network_link(path, label="output")', src)
        # Behavioural: cwd symlink to a local dir stays legal.
        from reelforge.core import atomic_write_text, read_bounded_text
        with tempfile.TemporaryDirectory() as td:
            real = pathlib.Path(td) / "real"
            real.mkdir()
            link = pathlib.Path(td) / "link"
            try:
                link.symlink_to(real, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            cwd = os.getcwd()
            try:
                os.chdir(link)
                atomic_write_text("hello", "note.txt")
                self.assertEqual(read_bounded_text("note.txt"), "hello")
            finally:
                os.chdir(cwd)


class Plugin6465(unittest.TestCase):
    def test_redaction_newline(self):
        sh = read("install.sh")
        self.assertEqual(sh.count("tr '\\011\\012\\015' ' '"), 4)
        self.assertEqual(sh.count("tr '\\012\\015' ' ' | tr -d"), 3)
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            self.assertIn('-replace "[`r`n]", \' \'', read(rel), rel)

    def test_ps4_doctor_and_limits(self):
        doctor = read(".claude/commands/doctor.md")
        self.assertIn("env -u BASH_ENV -u ENV -u PS4 -u SHELLOPTS",
                      doctor)
        self.assertIn("PS4", read("install.sh")[:400])
        self.assertIn("PS4", read("scripts/macos/render-example.sh")[:400])

    def test_unc_path_dropped(self):
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    "scripts/windows/Render-Example.ps1"):
            text = read(rel)
            self.assertNotIn("'^([A-Za-z]:[\\\\/]|\\\\\\\\)'", text, rel)
            self.assertIn("'^[A-Za-z]:[\\\\/]'", text, rel)

    def test_printed_command_quoting(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("-File '$($RepoRoot.Path -replace \"'\", \"''\")",
                      setup)
        sh = read("install.sh")
        self.assertIn("BREW_SQ=", sh)
        self.assertIn("SCRIPTS_SQ=", sh)
        self.assertNotIn('export PATH=\\"$SCRIPTS:', sh)

    def test_hook_nounset(self):
        hooks = json.loads(read("hooks/hooks.json"))
        command = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
        self.assertTrue(command.startswith("set +x +u;"), command[:40])

    def test_build_temp_env_denylist(self):
        names = ("CC", "CFLAGS", "LDFLAGS", "ARCHFLAGS", "CL", "LINK",
                 "INCLUDE", "LIB", "TMPDIR", "TEMP", "TMP")
        sh = read("install.sh")
        for name in names:
            self.assertGreaterEqual(
                len(re.findall(rf"\b{name}\b", sh)), 2, name)
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            for name in names:
                self.assertGreaterEqual(text.count(f'"{name}"'), 3,
                                        f"{rel} {name}")
        doctor = read(".claude/commands/doctor.md")
        for name in names:
            self.assertIn(f"`{name}`", doctor, name)


if __name__ == "__main__":
    unittest.main()
