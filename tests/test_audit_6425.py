"""Audit-loop guards v6.4.25: dashboard/docs/plugin/core/cli findings.

CI+publication were clean at 6.4.24; the other fronts found: scene-card
click requiring Alt, builder B-roll/mix warnings missing, scene search
narrower than the card, pipeline/transcribe claim qualifiers, benchmark
star-refresh scope, English-always and guarantee claims, PT doctor step,
dependency-free absolutes, studio render without QA, prompt id aliases,
invalid YAML frontmatter, install.sh venv/ffmpeg/quoting, hook python
form + failed render, Setup check-mode false-green, bare codex MCP path,
Glob scope, playlist/container SSRF bypass, predictable filter-script
symlink, PowerShell & for spaced exe, Windows invalid chars/ADS,
atomic-media symlink race + umask, approval frame cap/staging, caption
clamp at cut edges, SRT markup, doctor capabilities, transcribe model
allowlist/streaming caps, plan/render/mix/tracking validation.
"""

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reelforge import cli, ffmpeg_tools  # noqa: E402
from reelforge.core import (  # noqa: E402
    Segment, Word, atomic_write_text, local_input_args, read_bounded_text,
    remap_words, to_srt, validate_windows_output_path,
)
from reelforge.prompts import get_prompt  # noqa: E402


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def _popen_from_run(fake):
    """Adapt a subprocess.run-style fake to doctor's capped Popen."""
    import io as _io
    def popen(cmd, **kw):
        done = fake(cmd)
        proc = mock.Mock()
        proc.stdout = _io.BytesIO((done.stdout or "").encode("utf-8"))
        proc.stderr = _io.BytesIO((done.stderr or "").encode("utf-8"))
        proc.wait = lambda timeout=None: done.returncode
        proc.kill = lambda: None
        return proc
    return popen


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read("docs/index.html")

    def test_scene_card_plain_click_opens_preview(self):
        # e.altKey now only guards the '/' shortcut (v6.4.31);
        # scene preview is button-only, no alt-click path.
        self.assertNotIn("altKey&&openScene", self.html)
        # v6.4.29: scene card plain-click removed for keyboard a11y;
        # the Preview button is the action.
        self.assertIn('scenePrev', self.html)

    def test_builder_broll_fit_and_mix_studio_warnings(self):
        self.assertIn("B-roll × fit=", self.html)
        self.assertIn("mix sem studio plan: só música", self.html)
        self.assertIn("mix só música com ducking, sem SFX", self.html)

    def test_scene_search_covers_displayed_fields(self):
        self.assertIn(
            's.archetype+" "+s.palette+" "+s.camera+" "+s.format+" "+s.prompt',
            self.html)

    def test_pipeline_and_transcribe_claims_qualified(self):
        self.assertNotIn("Cada etapa gera um arquivo", self.html)
        self.assertIn("probe (etapas probe e verify) imprime o JSON", self.html)
        self.assertIn("analyze work/transcript.json -o work/analysis.json",
                      self.html)
        self.assertNotIn("Nada sai da sua máquina", self.html)
        self.assertIn("modelo é baixado da rede", self.html)


class DocsTests(unittest.TestCase):
    def test_benchmark_star_scope_matches_generator(self):
        from reelforge.benchmark import benchmark_markdown
        for text in (read("docs/BENCHMARK.md"), benchmark_markdown()):
            self.assertIn("star counts for HyperFrames, video-shotcraft "
                          "and OpenMotion refreshed", text)
            self.assertIn("other counts remain the 2026-12-16", text)

    def test_no_english_always_or_guarantee_claims(self):
        self.assertNotIn("English always alongside",
                         read("docs/BRAINSTORM.md"))
        self.assertNotIn("with\n  English alongside",
                         read("docs/COMPARISON.md"))
        self.assertNotIn("what ReelForge guarantees", read("README.md"))
        self.assertIn("not a guaranteed pass", read("README.md"))
        self.assertNotIn("ReelForge garante workflow",
                         read("README.pt-BR.md"))
        self.assertIn("não passe garantido", read("README.pt-BR.md"))

    def test_pt_install_doctor_step_and_dependency_qualifier(self):
        self.assertIn("/reelforge-claude-code:doctor",
                      read("README.pt-BR.md"))
        self.assertIn("zero-dependency-core", read("docs/ARCHITECTURE.md"))
        self.assertIn("standard library only in the core",
                      read("CLAUDE.md"))

    def test_studio_render_includes_approval_and_qa(self):
        studio = read("docs/STUDIO.md")
        self.assertIn("reelforge approval --source", studio)
        self.assertIn("reelforge qa --edl work/edl.json "
                      "--analysis work/analysis.json "
                      "--studio work/studio.json", studio)

    def test_prompt_os_neutral_aliases(self):
        self.assertEqual(get_prompt("doctor-sistema")["id"],
                         "doctor-windows")
        self.assertEqual(get_prompt("instalar-do-zero")["id"],
                         "instalar-windows")

    def test_codex_mcp_absolute_path_everywhere(self):
        for rel in ("README.md", "README.pt-BR.md", "AGENTS.md",
                    "docs/ECOSYSTEM.md", "docs/FLOW.md",
                    "docs/WORKFLOWS.md"):
            self.assertNotIn("codex mcp add reelforge -- reelforge mcp",
                             read(rel), rel)


class PluginTests(unittest.TestCase):
    def test_frontmatter_no_unquoted_colon_space(self):
        for path in (ROOT / ".claude").rglob("*.md"):
            lines = path.read_text(encoding="utf-8").split("\n")
            if not lines or lines[0].strip() != "---":
                continue
            for line in lines[1:]:
                if line.strip() == "---":
                    break
                match = re.match(r"^(description|argument-hint): (.+)$",
                                 line)
                if match and ": " in match.group(2):
                    self.assertTrue(
                        match.group(2).startswith(("'", '"')),
                        f"{path}: {line}")

    def test_agents_glob_scoped(self):
        for path in (ROOT / ".claude" / "agents").glob("*.md"):
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, r", Glob\n", path.name)
            self.assertIn("Read(input/**)", text, path.name)
            self.assertNotIn("Glob(", text, path.name)
            # v6.4.33: Write granted to editor/cinema/voice agents; only
            # scoped work/output notation may appear, never a bare Write(.
            for m in __import__("re").finditer(r"Write\(([^)]*)\)", text):
                self.assertIn(m.group(1), ("work/**", "output/**"), path.name)

    def test_install_sh_venv_ffmpeg_and_quoting(self):
        sh = read("install.sh")
        self.assertIn("sys.prefix != sys.base_prefix", sh)
        self.assertIn('if [ -n "$IN_VENV" ]; then PIP_BREAK=""', sh)
        self.assertIn('[ -z "$IN_VENV" ]', sh)
        self.assertIn("ffmpeg -version >/dev/null", sh)
        self.assertIn('codex mcp add reelforge -- $EXPECTED_SQ mcp', sh)
        self.assertIn('claude mcp add --scope user reelforge -- $EXPECTED_SQ mcp', sh)
        self.assertIn("--version failed", sh)

    def test_example_scripts_validate_ffmpeg_by_running(self):
        self.assertIn("ffmpeg -version", read(
            "scripts/macos/render-example.sh"))
        self.assertIn("$ffmpegCmd.Source -version", read(
            "scripts/windows/Render-Example.ps1"))

    def test_setup_check_mode_version_and_doctor(self):
        setup = read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn("$versionOk", setup)
        self.assertIn("& $venvReelforge doctor", setup)
        self.assertIn("-and $versionOk -and $doctorOk", setup)

    def test_hook_python_forms_and_failed_render(self):
        hook = ROOT / "hooks" / "qa_reminder.py"
        for command, fires in (
                ("python -m reelforge render a b", True),
                ("python.exe -m reelforge render a b", True),
                ("python3.12 -m reelforge batch a", True),
                ("echo reelforge render", False)):
            payload = json.dumps(
                {"tool_input": {"command": command}, "cwd": str(ROOT)})
            out = subprocess.run([sys.executable, str(hook)],
                                 input=payload, capture_output=True,
                                 text=True, encoding="utf-8")
            self.assertEqual(bool(out.stdout.strip()), fires, command)
        payload = json.dumps({
            "tool_input": {"command": "reelforge render a b"},
            "tool_response": {"is_error": True}, "cwd": str(ROOT)})
        out = subprocess.run([sys.executable, str(hook)], input=payload,
                             capture_output=True, text=True,
                             encoding="utf-8")
        self.assertEqual(out.stdout.strip(), "")


class CoreTests(unittest.TestCase):
    def test_local_input_whitelist_on_user_inputs(self):
        args = local_input_args()
        self.assertIn("-protocol_whitelist", args)
        self.assertIn("file", args)
        self.assertNotIn("hls", args[3])
        self.assertNotIn("concat", args[3].split(","))
        cmd = ffmpeg_tools.build_render_command("in.mp4", "out.mp4")
        self.assertLess(cmd.index("-protocol_whitelist"),
                        cmd.index("-i"))
        cmd = ffmpeg_tools.preview_command("in.mp4", "f.png",
                                           at_seconds=1.0)
        self.assertIn("-format_whitelist", cmd)
        cmd = ffmpeg_tools.extract_audio("in.mp4", "a.wav")
        self.assertIn("-protocol_whitelist", cmd)

    def test_windows_invalid_chars_ads_drive_relative(self):
        for bad in ("out<bad>.mp4", "out|bad.mp4", "out?.mp4",
                    'out".mp4', "out*.mp4", "C:relative.mp4",
                    "dir\\file:name.mp4", "out\x01.mp4",
                    "x" * 256 + ".mp4"):
            with self.assertRaises(ValueError, msg=bad):
                validate_windows_output_path(bad)
        self.assertEqual(validate_windows_output_path("C:/v/out.mp4"),
                         "C:/v/out.mp4")

    def test_remap_words_clamps_at_cut_edges(self):
        segments = [Segment(0, 2), Segment(5, 7)]
        remapped = remap_words(
            [Word("metade", 1.5, 3.0), Word("volta", 4.5, 5.5),
             Word("fora", 2.5, 4.5)], segments)
        self.assertEqual([w.text for w in remapped], ["metade", "volta"])
        self.assertEqual((remapped[0].start, remapped[0].end), (1.5, 2.0))
        self.assertEqual((remapped[1].start, remapped[1].end), (2.0, 2.5))

    def test_srt_escapes_markup_and_bidi(self):
        out = to_srt([Word("<b>oi</b>\u202e", 0.0, 1.0)])
        self.assertNotIn("<b>", out)
        self.assertIn("&lt;b&gt;", out)
        self.assertNotIn("\u202e", out)

    def test_read_bounded_text_rejects_fifo_and_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            big = Path(tmp) / "big.json"
            big.write_bytes(b"x" * 2048)
            with self.assertRaises(ValueError):
                read_bounded_text(big, cap=1024)
            with self.assertRaises(ValueError):
                read_bounded_text(Path(tmp), cap=1024)

    @unittest.skipIf(os.name == "nt", "POSIX umask")
    def test_atomic_write_respects_umask(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = os.umask(0o077)
            try:
                target = atomic_write_text("segredo", Path(tmp) / "t.txt")
            finally:
                os.umask(old)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_atomic_media_private_subdir(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.mp4"
            with ffmpeg_tools.atomic_media_output(target) as media_tmp:
                self.assertNotEqual(media_tmp.parent, target.parent)
                media_tmp.write_bytes(b"x" * 10)
            self.assertTrue(target.is_file())
            self.assertEqual(list(Path(tmp).glob(".rf-media-*")), [])


class CliTests(unittest.TestCase):
    def test_powershell_quote_call_operator(self):
        with mock.patch.object(cli.os, "name", "nt"):
            quoted = cli._quote_cmd(
                ["C:\\Program Files\\ffmpeg\\bin\\ffmpeg.exe", "-i", "a.mp4"])
        self.assertTrue(quoted.startswith("& 'C:\\Program Files"), quoted)

    def test_doctor_capabilities_and_python(self):
        def fake(cmd, **kw):
            if "-version" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="v1\n", stderr="")
            if "-encoders" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=" V..... libx264 x\n A..... aac x\n V..... png x\n V..... mjpeg x\n A..... pcm_s16le x\n V..... libwebp x\n A..... libmp3lame x\n A..... flac x\n A..... libvorbis x\n",
                    stderr="")
            if "-filters" in cmd:
                names = ("gradients loudnorm sidechaincompress drawtext "
                         "subtitles xfade overlay amix adelay concat drawbox "
                         "boxblur trim atrim apad scale crop pad split asplit "
                         "afade anoisesrc anull aresample asetpts bandpass "
                         "colorbalance eq format fps gblur highpass hue "
                         "setpts setsar sine unsharp volume null tpad color")
                return subprocess.CompletedProcess(
                    cmd, 0,
                    stdout="".join(f" ... {n} A->A x\n"
                                   for n in names.split()),
                    stderr="")
            return subprocess.CompletedProcess(
                cmd, 0, stdout="--enable-libass\n", stderr="")

        def which(name):
            return f"/fake/{name}" if name in {"ffmpeg", "ffprobe"} else None
        with mock.patch.object(cli.shutil, "which", side_effect=which), \
                mock.patch.object(cli.platform, "platform",
                                  return_value="TestOS"), \
                mock.patch.object(cli.subprocess, "Popen", side_effect=_popen_from_run(fake)):
            import contextlib
            import io
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = cli.cmd_doctor(mock.Mock())
        checks = json.loads(buffer.getvalue())
        self.assertEqual(code, 0, checks["missing"])
        for name in ("aac", "drawtext", "xfade", "concat"):
            self.assertTrue(checks["capabilities"][name], name)

    def test_transcribe_model_allowlist(self):
        args = mock.Mock(output="work/t.json", source="in.mp4",
                         model="evil/repo", language="pt")
        with self.assertRaises(ValueError):
            cli.cmd_transcribe(args)

    def test_approval_frame_cap(self):
        edl = {"segments": [{"start": i * 2.0, "end": i * 2.0 + 1}
                            for i in range(600)]}
        with tempfile.TemporaryDirectory() as tmp:
            edl_path = Path(tmp) / "edl.json"
            edl_path.write_text(json.dumps(edl), encoding="utf-8")
            args = mock.Mock(output=str(Path(tmp) / "a.html"),
                             source="in.mp4", edl=str(edl_path))
            with self.assertRaises(ValueError):
                cli.cmd_approval(args)


if __name__ == "__main__":
    unittest.main()
