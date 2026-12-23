"""Guards for the 6.4.65 code-front audit fixes.

Each test pins one defect class found in the round: the mix
builder's shadowed helper, the MCP drain deadline, ASS Format/
PlayResY measurement, deep FBX traversal, one-phrase studio
plans, sub-centisecond progress dots, square covers, OpenCV
backend pinning, git config hygiene, Whisper env hygiene and
dash-leading voice paths.
"""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (audio_mix, cli, distribute, ecosystem, mcp_server,
                       motion, qa, studio, three_d, tracking, voice)
from reelforge.core import Word, require_distinct_output


class MixBuilderTests(unittest.TestCase):
    def test_mix_with_cues_builds(self):
        # _cue_path was assigned as a local inside build_mix_command,
        # so every cue build died with UnboundLocalError.
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", music="m.mp3",
            cues=[{"at": 0.5, "kind": "pop"}], duration=10)
        self.assertEqual(command[-1], "o.mp4")
        self.assertTrue(any("pop.wav" in part for part in command))

    @unittest.skipIf(os.name == "nt", "POSIX backslash is a filename char")
    def test_sfx_dir_backslash_kept_on_posix(self):
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", cues=[{"at": 0, "kind": "pop"}],
            sfx_dir=r"a\b", duration=10)
        self.assertIn(r"a\b/pop.wav", command)

    def test_cue_label_surrogate_stripped(self):
        cues = audio_mix.cue_sheet_from_studio({"scenes": [
            {"start": 0.0, "index": 0, "sfx": "whoosh \ud800"}]})
        self.assertEqual(cues[0]["label"], "whoosh ")
        cues[0]["label"].encode("utf-8")  # must not raise


@unittest.skipIf(os.name == "nt", "POSIX pipe drain")
class McpDrainTests(unittest.TestCase):
    def _serve_pipe(self, chunks, close=True, **patches):
        read_fd, write_fd = os.pipe()

        def writer():
            for chunk in chunks:
                os.write(write_fd, chunk)
            if close:
                os.close(write_fd)

        threading.Thread(target=writer, daemon=True).start()
        out = io.StringIO()
        fake_in = io.TextIOWrapper(os.fdopen(read_fd, "rb"),
                                   encoding="utf-8")
        contexts = [
            mock.patch.object(sys, "stdin", fake_in),
            mock.patch.object(sys, "stdout", out),
            mock.patch.object(mcp_server, "MAX_LINE_BYTES", 1000),
            mock.patch.object(mcp_server, "MAX_LINE_CHARS", 250),
        ] + [mock.patch.object(mcp_server, name, value)
             for name, value in patches.items()]
        for context in contexts:
            context.start()
        try:
            code = mcp_server.serve()
        finally:
            for context in reversed(contexts):
                context.stop()
            fake_in.close()
        return code, out.getvalue(), write_fd

    def test_oversized_then_ping_same_chunk(self):
        # Bytes past the oversized newline belong to the next
        # request; the drain must push them back, not eat them.
        ping = json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"})
        code, out, _ = self._serve_pipe(
            [("x" * 2000 + "\n" + ping + "\n").encode()])
        self.assertEqual(code, 0)
        responses = [json.loads(line) for line in out.splitlines()]
        self.assertEqual(responses[0]["error"]["code"], -32600)
        self.assertEqual(responses[1]["id"], 2)

    def test_silent_peer_mid_line_hits_deadline(self):
        # peek()/readline() on the blocking buffer used to pin the
        # server forever here; the drain deadline must close it.
        code, out, write_fd = self._serve_pipe(
            [b"x" * 2000], close=False, DRAIN_DEADLINE_SECONDS=0.5)
        os.close(write_fd)
        self.assertEqual(code, 0)
        self.assertIn("closing connection", out)


class QaCaptionTests(unittest.TestCase):
    def _check(self, ass):
        report = qa.self_check(captions_ass=ass)
        return next(c for c in report["checks"]
                    if c["check"] == "caption size legible")

    def test_reordered_format_fontsize_index(self):
        # Fontsize is the 4th field here; the old fixed third-field
        # read measured 10 and failed a legible file (and vice
        # versa could approve an illegible one).
        ass = ("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n"
               "[V4+ Styles]\n"
               "Format: Name, Fontname, ScaleX, Fontsize\n"
               "Style: X,Arial,10,64\n")
        self.assertTrue(self._check(ass)["pass"])

    def test_format_without_or_duplicate_fontsize_fails(self):
        for fmt in ("Format: Name, Fontname, ScaleX",
                    "Format: Name, Fontsize, Fontsize"):
            ass = ("[Script Info]\nPlayResX: 1080\nPlayResY: 1920\n"
                   "[V4+ Styles]\n" + fmt + "\nStyle: X,64,64\n")
            self.assertFalse(self._check(ass)["pass"], fmt)

    def test_playresy_scales_fontsize(self):
        # 1080x7680 at fs64 renders ~16px on a 1920-tall frame;
        # the X-only scale approved it.
        ass = ("[Script Info]\nPlayResX: 1080\nPlayResY: 7680\n"
               "[V4+ Styles]\n"
               "Format: Name, Fontname, Fontsize\n"
               "Style: X,Arial,64\n")
        self.assertFalse(self._check(ass)["pass"])
        ass = ass.replace("PlayResY: 7680", "PlayResY: 1920")
        self.assertTrue(self._check(ass)["pass"])


class FbxDeepTraversalTests(unittest.TestCase):
    def test_deep_and_long_segment_traversal_refused(self):
        for payload in (b"../" + b"a/" * 20 + b"tex.png",
                        b"../" + b"a" * 200 + b"/tex.png",
                        b"C:" + b"a/" * 20 + b"tex.png",
                        b"/etc/" + b"a/" * 20 + b"tex.png",
                        b"~/" + b"a/" * 20 + b"tex.png"):
            self.assertTrue(
                three_d._fbx_embedded_absolute_path(payload), payload)

    def test_relative_texture_still_passes(self):
        self.assertFalse(three_d._fbx_embedded_absolute_path(
            b"textures/wood.png"))
        self.assertFalse(three_d._fbx_embedded_absolute_path(
            b"../" * 5000 + b"notes.txt"))


class StudioMotionCoverTests(unittest.TestCase):
    def test_one_phrase_keeps_hook_and_gains_cta(self):
        plan = studio.studio_plan([Word("Oi.", 0.0, 0.5)])
        jobs = [scene["job"] for scene in plan["scenes"]]
        self.assertEqual(jobs, ["hook", "cta"])

    def test_progress_ring_sub_centisecond(self):
        ass = motion.progress_ring_ass(duration=0.004)
        times = re.findall(r"Dialogue: 2,([^,]+),([^,]+),", ass)
        self.assertEqual(len(times), 12)
        # One centisecond tick is the format floor; nothing may
        # leak past it and every start compresses inside it.
        self.assertTrue(all(end == "0:00:00.01" for _, end in times))
        self.assertTrue(all(start == "0:00:00.00" for start, _ in times))
        ass = motion.progress_ring_ass(duration=1.234)
        ends = {end for _, end in
                re.findall(r"Dialogue: 2,([^,]+),([^,]+),", ass)}
        self.assertEqual(ends, {"0:00:01.23"})

    def test_square_cover_scales_by_height(self):
        ass = distribute.cover_ass(
            "UM TITULO BEM GRANDE PARA TESTAR A CAPA QUADRADA",
            "subtitulo de teste", width=1080, height=1080)
        style = next(line for line in ass.splitlines()
                     if line.startswith("Style: Cover,"))
        self.assertEqual(int(style.split(",")[2]), 66)  # not 118
        portrait = distribute.cover_ass("Titulo", width=1080, height=1920)
        style = next(line for line in portrait.splitlines()
                     if line.startswith("Style: Cover,"))
        self.assertEqual(int(style.split(",")[2]), 118)


class TrackingBackendTests(unittest.TestCase):
    def test_cap_ffmpeg_pinned_and_priority_env_cleared(self):
        seen = {}

        def fake_capture(path, backend=None):
            seen["backend"] = backend
            seen["priority"] = {
                name: value for name, value in os.environ.items()
                if name.startswith("OPENCV_VIDEOIO_PRIORITY_")}
            return types.SimpleNamespace(
                isOpened=lambda: True, release=lambda: None,
                get=lambda prop: 30.0, read=lambda: (False, None))

        fake_cv2 = types.SimpleNamespace(
            data=types.SimpleNamespace(haarcascades="/fake/"),
            CascadeClassifier=lambda path: types.SimpleNamespace(
                empty=lambda: False),
            VideoCapture=fake_capture,
            CAP_FFMPEG=1900, CAP_PROP_FPS=5)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "v.mp4"
            source.write_bytes(b"x")
            with mock.patch.dict(sys.modules, {"cv2": fake_cv2}), \
                    mock.patch.dict(os.environ, {
                        "OPENCV_VIDEOIO_PRIORITY_FFMPEG": "0",
                        "OPENCV_VIDEOIO_PRIORITY_GSTREAMER": "99"}), \
                    mock.patch("reelforge.ffmpeg_tools.probe",
                               return_value={"format_name": "mov,mp4",
                                             "width": 100,
                                             "height": 100}):
                with self.assertRaises(ValueError):
                    tracking.detect_faces_opencv(source)
                # Restored after the open.
                self.assertEqual(
                    os.environ["OPENCV_VIDEOIO_PRIORITY_GSTREAMER"], "99")
        self.assertEqual(seen["backend"], 1900)
        self.assertEqual(seen["priority"], {})


class EcosystemGitTests(unittest.TestCase):
    def test_git_config_null_device_and_no_fsmonitor_pager(self):
        for row in ecosystem.catalog():
            for command in row["install_commands"][1:]:
                self.assertIn("GIT_CONFIG_GLOBAL=/dev/null", command)
                self.assertIn("GIT_CONFIG_SYSTEM=/dev/null", command)
                self.assertNotIn("unset GIT_EXEC_PATH GIT_SSH_COMMAND "
                                 "GIT_SSH GIT_ASKPASS GIT_CONFIG_COUNT "
                                 "GIT_CONFIG_GLOBAL", command)
            clone = row["install_commands"][1]
            checkout = row["install_commands"][3]
            for command in (clone, checkout, row["install_posix"]):
                self.assertIn("-c core.fsmonitor=false", command)
                self.assertIn("-c core.pager=cat", command)
            windows = row["install_windows"]
            self.assertIn("$env:GIT_CONFIG_GLOBAL='NUL'", windows)
            self.assertIn("$env:GIT_CONFIG_SYSTEM='NUL'", windows)
            self.assertIn("-c core.fsmonitor=false", windows)
            self.assertIn("-c core.pager=cat", windows)


class TranscribeEnvTests(unittest.TestCase):
    def test_hf_and_proxy_env_cleared_for_construction(self):
        seen = {}

        class FakeModel:
            def __init__(self, *args, **kwargs):
                seen.update({name: os.environ.get(name) for name in (
                    "HF_HOME", "HUGGINGFACE_HUB_CACHE", "HF_HUB_CACHE",
                    "HF_HUB_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
                    "HF_HUB_DISABLE_ANYTHING", "HTTPS_PROXY",
                    "http_proxy", "SSL_CERT_FILE",
                    "REQUESTS_CA_BUNDLE")})

            def transcribe(self, *args, **kwargs):
                segment = types.SimpleNamespace(
                    start=0.0, end=1.0, text="oi",
                    words=[types.SimpleNamespace(
                        word="oi", start=0.0, end=1.0)])
                return [segment], types.SimpleNamespace(language="pt")

        planted = {name: "planted" for name in (
            "HF_HOME", "HUGGINGFACE_HUB_CACHE", "HF_HUB_CACHE",
            "HF_HUB_OFFLINE", "HF_HUB_DISABLE_TELEMETRY",
            "HF_HUB_DISABLE_ANYTHING", "HTTPS_PROXY", "http_proxy",
            "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")}
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in.mp4"
            source.write_bytes(b"x")
            args = argparse.Namespace(
                output=str(Path(tmp) / "t.json"), source=str(source),
                model="small", language="pt")
            fake_module = types.SimpleNamespace(WhisperModel=FakeModel)
            with mock.patch.dict(sys.modules,
                                 {"faster_whisper": fake_module}), \
                    mock.patch.dict(os.environ, planted), \
                    mock.patch.object(cli, "_run_media"):
                cli.cmd_transcribe(args)
                # Restored exactly after construction.
                for name in planted:
                    self.assertEqual(os.environ[name], "planted", name)
        self.assertEqual(set(seen.values()), {None})


class VoiceDashPathTests(unittest.TestCase):
    def _posix(self, output):
        plan = voice.provider_plan(
            "xtts", sample="ref.wav", script="Ola.", output=output)
        return plan["setup_commands_by_platform"]["posix"][0]

    def test_normal_setup_dirs_substring(self):
        self.assertIn("; mkdir -p work;", self._posix(r"a\b\voice.wav"))
        self.assertIn("; mkdir -p work a/b;",
                      self._posix("a/b/voice.wav"))

    def test_dash_paths_get_mkdir_dashdash_and_find_prefix(self):
        command = self._posix("-out/voice.wav")
        self.assertIn("mkdir -p -- work -out", command)
        self.assertIn("find ./-out/voice.wav", command)
        command = self._posix("-voice.wav")
        self.assertIn("find ./-voice.wav", command)

    @unittest.skipIf(os.name == "nt", "POSIX setup execution")
    def test_dash_dir_setup_runs(self):
        command = self._posix("-out/voice.wav")
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["sh", "-c", command], cwd=tmp, check=True)
            self.assertTrue((Path(tmp) / "-out").is_dir())
            self.assertTrue((Path(tmp) / "work").is_dir())


class DistinctOutputTests(unittest.TestCase):
    def test_hardlink_and_symlink_alias_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.mp4"
            source.write_bytes(b"fake")
            hard = root / "hard.mp4"
            os.link(source, hard)
            with self.assertRaisesRegex(ValueError, "must differ from"):
                require_distinct_output(
                    [("input", source)], hard, output_label="output")
            link = root / "link.mp4"
            try:
                link.symlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "must differ from"):
                require_distinct_output(
                    [("input", source)], link, output_label="output")


if __name__ == "__main__":
    unittest.main()
