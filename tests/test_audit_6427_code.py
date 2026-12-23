"""Audit 6.4.27 (code): voice raw_file leak, forged b-roll catalog,
symlink ELOOP wording (tracking/voice/broll/core), read_bounded_text
TOCTOU/FIFO, approval stale-frame scope, cinema title cap, crop t cap,
qa source_duration=0, hook order, tiny duration, doctor broken-FFmpeg
capabilities, Blender selected_objects guard, grade_filter allowlist,
dead imports."""
from __future__ import annotations

import argparse
import ast
import contextlib
import io
import json
import os
import pathlib
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (broll, cinema, cli, ffmpeg_tools, qa, three_d,  # noqa: E402
                       tracking, voice)
from reelforge.core import (Word, analyze_transcript,  # noqa: E402
                            plan_keep_segments, read_bounded_text)
from reelforge.styles import GRADES  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SYMLINK_MSG = "symlink not accepted; pass the real file"


def _write_wav(path: Path, *, width: int = 2) -> None:
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(width)
        handle.setframerate(16000)
        if width == 2:
            handle.writeframes(struct.pack("<16000h", *([1000] * 16000)))
        else:
            handle.writeframes(bytes([128] * 16000))


def _symlink_or_skip(test: unittest.TestCase, target: Path,
                     link: Path) -> None:
    try:
        link.symlink_to(target)
    except (OSError, NotImplementedError) as error:
        test.skipTest(f"symlink unavailable: {error}")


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


class VoiceRawFileTests(unittest.TestCase):
    def _analyze_capturing(self, path):
        """(captured_raw, report_or_exception); mock stays active
        for the whole analyze call."""
        captured = {}
        real_open = wave.open

        def capturing(fileobj, mode="rb"):
            captured["raw"] = fileobj
            return real_open(fileobj, mode)

        with mock.patch.object(voice.wave, "open", side_effect=capturing):
            try:
                return captured, voice.analyze_wav_sample(path)
            except Exception as error:  # noqa: BLE001 - asserted by caller
                return captured, error

    def test_raw_file_closed_on_success_and_validation_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = Path(tmp) / "good.wav"
            _write_wav(good)
            captured, report = self._analyze_capturing(good)
            self.assertEqual(report["sample_rate"], 16000)
            self.assertTrue(captured["raw"].closed)

            bad_width = Path(tmp) / "bad.wav"
            _write_wav(bad_width, width=1)
            captured, error = self._analyze_capturing(bad_width)
            self.assertIsInstance(error, ValueError)
            self.assertIn("16-bit", str(error))
            self.assertTrue(captured["raw"].closed)

            not_wav = Path(tmp) / "not.wav"
            not_wav.write_bytes(b"not a wav at all")
            captured, error = self._analyze_capturing(not_wav)
            self.assertIsInstance(error, ValueError)
            self.assertTrue(captured["raw"].closed)


class BrollForgedCatalogTests(unittest.TestCase):
    WORDS = [Word("gancho", 0.0, 0.5), Word("cidade noite agora", 4.0, 5.0)]

    def test_missing_or_nonstring_license_and_path_name_the_field(self):
        cases = [
            ({"path": "a.mp4", "tokens": ["cidade"]}, "'license'"),
            ({"path": "a.mp4", "tokens": ["cidade"], "license": 123},
             "'license'"),
            ({"path": "a.mp4", "tokens": ["cidade"], "license": None},
             "'license'"),
            ({"tokens": ["cidade"], "license": "CC0"}, "'path'"),
            ({"path": 123, "tokens": ["cidade"], "license": "CC0"},
             "'path'"),
            ({"path": ["a.mp4"], "tokens": ["cidade"], "license": "CC0"},
             "'path'"),
        ]
        for asset, field in cases:
            with self.subTest(asset=asset):
                with self.assertRaises(ValueError) as caught:
                    broll.match_assets("cidade", [asset])
                self.assertIn(field, str(caught.exception))
                with self.assertRaises(ValueError) as caught:
                    broll.plan_broll(self.WORDS, [asset])
                self.assertIn(field, str(caught.exception))

    def test_valid_catalog_still_matches_and_plans(self):
        catalog = [{"path": "a.mp4", "tokens": ["cidade"],
                    "license": "CC0"}]
        self.assertEqual(
            broll.match_assets("cidade", catalog)[0]["license"], "CC0")
        plan = broll.plan_broll(self.WORDS, catalog)
        self.assertEqual(plan["slots"][0]["license"], "CC0")


class SymlinkWordingTests(unittest.TestCase):
    def test_tracking_voice_core_symlink_clear_message(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            detections = root / "det.json"
            detections.write_text(
                json.dumps([{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}]),
                encoding="utf-8")
            det_link = root / "det-link.json"
            _symlink_or_skip(self, detections, det_link)
            with self.assertRaisesRegex(ValueError, SYMLINK_MSG):
                tracking.load_detections(det_link)

            wav = root / "voice.wav"
            _write_wav(wav)
            wav_link = root / "voice-link.wav"
            _symlink_or_skip(self, wav, wav_link)
            with self.assertRaisesRegex(ValueError, SYMLINK_MSG):
                voice.analyze_wav_sample(wav_link)

            text = root / "t.json"
            text.write_text("{}", encoding="utf-8")
            text_link = root / "t-link.json"
            _symlink_or_skip(self, text, text_link)
            with self.assertRaisesRegex(ValueError, SYMLINK_MSG):
                read_bounded_text(text_link)

    def test_broll_sidecar_symlink_clear_message_not_silent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            real_sidecar = root / "real.json"
            real_sidecar.write_text(
                json.dumps({"license": "CC0"}), encoding="utf-8")
            _symlink_or_skip(self, real_sidecar, root / "clip.mp4.json")
            catalog = broll.scan_catalog(root)
            self.assertEqual(len(catalog), 1)
            self.assertIn(SYMLINK_MSG, catalog[0]["sidecar_error"])


class ReadBoundedTextTests(unittest.TestCase):
    def test_regular_missing_dir_oversize(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ok = root / "ok.txt"
            ok.write_text("olá", encoding="utf-8")
            self.assertEqual(read_bounded_text(ok), "olá")
            with self.assertRaisesRegex(ValueError, "not found"):
                read_bounded_text(root / "missing.txt")
            with self.assertRaisesRegex(ValueError, "regular file"):
                read_bounded_text(root)
            big = root / "big.txt"
            big.write_bytes(b"x" * 2048)
            with self.assertRaisesRegex(ValueError, "too large"):
                read_bounded_text(big, cap=1024)

    @unittest.skipIf(os.name == "nt", "FIFO is POSIX")
    def test_fifo_rejected_without_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo = Path(tmp) / "pipe.json"
            os.mkfifo(fifo)
            outcome = {}

            def read():
                try:
                    read_bounded_text(fifo)
                except Exception as error:  # noqa: BLE001 - asserted below
                    outcome["error"] = error

            worker = threading.Thread(target=read, daemon=True)
            worker.start()
            worker.join(timeout=5)
            self.assertFalse(worker.is_alive(), "read_bounded_text blocked on FIFO")
            self.assertIsInstance(outcome.get("error"), ValueError)
            self.assertIn("regular file", str(outcome["error"]))


class ApprovalStaleFrameTests(unittest.TestCase):
    def test_only_canonical_previous_frames_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            edl = {"source": "in.mp4", "source_duration": 10,
                   "segments": [{"start": 0, "end": 2}]}
            edl_path = root / "edl.json"
            edl_path.write_text(json.dumps(edl), encoding="utf-8")
            out = root / "sheet.html"
            frame_dir = root / "sheet-frames"
            frame_dir.mkdir()
            # Canonical names a previous (larger) approval generated.
            for name in ("cut-001.jpg", "cut-511.jpg"):
                (frame_dir / name).write_bytes(b"stale")
            # The user's own files: never generated by approval.
            for name in ("cut-512.jpg", "cut-999.jpg", "cut-0012.jpg",
                         "cut-holiday.jpg", "cut-1.jpg"):
                (frame_dir / name).write_bytes(b"mine")

            def fake_run(command, output, kind="video", **_kw):
                Path(output).write_bytes(b"new-frame")

            info = {"has_video": True, "width": 1080,
                    "video_duration": 10, "duration": 10}
            args = argparse.Namespace(source="in.mp4", edl=str(edl_path),
                                      output=str(out))
            with mock.patch.object(cli, "probe", return_value=info), \
                    mock.patch.object(cli, "_run_media", side_effect=fake_run), \
                    contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.cmd_approval(args), 0)
            self.assertEqual((frame_dir / "cut-000.jpg").read_bytes(),
                             b"new-frame")
            self.assertFalse((frame_dir / "cut-001.jpg").exists())
            self.assertFalse((frame_dir / "cut-511.jpg").exists())
            for name in ("cut-512.jpg", "cut-999.jpg", "cut-0012.jpg",
                         "cut-holiday.jpg", "cut-1.jpg"):
                self.assertEqual((frame_dir / name).read_bytes(), b"mine",
                                 name)


class CapsAndQaTests(unittest.TestCase):
    def test_cinema_filtergraph_title_cap_200(self):
        scene = {"palette": ["#000000", "#ffffff", "#ffd700"],
                 "duration": 3, "title": "x" * 201}
        with self.assertRaisesRegex(ValueError, "cap 200"):
            cinema.ffmpeg_filtergraph({"scenes": [scene]})
        scene["title"] = "x" * 200
        self.assertIn("drawtext", cinema.ffmpeg_filtergraph(
            {"scenes": [scene]}))

    def test_crop_expression_keyframe_t_cap(self):
        base = {"source": {"width": 100, "height": 100}, "crop": {"width": 100, "height": 100}}
        forged = {**base, "keyframes": [
            {"t": tracking.MAX_DETECTION_T + 1, "x": 0, "y": 0,
             "w": 100, "h": 100}]}
        with self.assertRaisesRegex(ValueError, "out of range"):
            tracking.crop_expression(forged)
        at_cap = {**base, "keyframes": [
            {"t": tracking.MAX_DETECTION_T, "x": 0, "y": 0,
             "w": 100, "h": 100}]}
        self.assertIn("crop=", tracking.crop_expression(at_cap))

    def test_qa_source_duration_zero_not_ignored(self):
        edl = {"source": "in.mp4", "source_duration": 0,
               "segments": [{"start": 0, "end": 2}]}
        with self.assertRaisesRegex(ValueError, "source_duration"):
            qa.self_check(edl=edl)
        # Absent field still falls back to kept duration.
        del edl["source_duration"]
        result = qa.self_check(edl=edl)
        self.assertTrue(result["checks"])

    def test_hook_first_3s_in_time_order(self):
        words = [Word("terceira", 2.0, 2.5), Word("primeira", 0.0, 0.5),
                 Word("segunda", 1.0, 1.5), Word("tarde", 9.0, 9.5)]
        self.assertEqual(analyze_transcript(words)["hook_first_3s"],
                         "primeira segunda terceira")

    def test_tiny_duration_clear_rejection(self):
        for duration in (1e-9, 0.0004):
            with self.assertRaisesRegex(ValueError, "too small"):
                plan_keep_segments([Word("oi", 0, 0.05)], duration=duration)
        # A genuinely short (but >= 1ms) source still plans.
        segments = plan_keep_segments([Word("oi", 0, 0.05)], duration=0.05)
        self.assertEqual(len(segments), 1)

    def test_blender_selected_objects_guard(self):
        script = three_d.blender_script("Hero", model_path="assets/p.glb")
        self.assertIn("if not bpy.context.selected_objects:", script)
        self.assertIn("no selected objects", script)
        compile(script, "blender_scene.py", "exec")  # generated code parses


class DoctorAndGradeTests(unittest.TestCase):
    def test_broken_ffmpeg_does_not_duplicate_capabilities(self):
        def fake(cmd, **_kw):
            rc = 1 if "ffmpeg" in cmd[0] else 0
            return subprocess.CompletedProcess(cmd, rc, stdout="v\n",
                                               stderr="")

        def which(name):
            return f"/fake/{name}" if name in {"ffmpeg", "ffprobe"} else None

        with mock.patch.object(cli.shutil, "which", side_effect=which), \
                mock.patch.object(cli.platform, "platform",
                                  return_value="TestOS"), \
                mock.patch.object(cli.subprocess, "Popen", side_effect=_popen_from_run(fake)):
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = cli.cmd_doctor(mock.Mock())
        checks = json.loads(buffer.getvalue())
        self.assertEqual(code, 1)
        self.assertIn("ffmpeg (-version failed)", checks["missing"])
        for name in checks["capabilities"]:
            self.assertNotIn(name, checks["missing"], name)

    def test_grade_filter_allowlist(self):
        for value in GRADES.values():
            graph = ffmpeg_tools.build_filter_graph(grade_filter=value)
            self.assertIn("[vout]", graph)
        for forged in ("eq=contrast=2", "movie=/etc/passwd",
                       "eq=contrast=1.08,drawtext=text=pwn", " eq=x"):
            with self.assertRaisesRegex(ValueError, "grade_filter"):
                ffmpeg_tools.build_filter_graph(grade_filter=forged)
            with self.assertRaisesRegex(ValueError, "grade_filter"):
                ffmpeg_tools.build_render_command(
                    "in.mp4", "out.mp4", grade_filter=forged)


class DeadImportTests(unittest.TestCase):
    def test_dead_imports_removed(self):
        expected_absent = {
            "src/reelforge/cli.py": {"math"},
            "src/reelforge/core.py": {"hashlib"},
            "src/reelforge/qa.py": {"math"},
            "src/reelforge/voice.py": {"subprocess"},
        }
        for rel, absent in expected_absent.items():
            tree = ast.parse((ROOT / rel).read_text(encoding="utf-8"))
            imported = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported.update(a.name.split(".")[0]
                                    for a in node.names)
            self.assertFalse(imported & absent, f"{rel}: {imported & absent}")


if __name__ == "__main__":
    unittest.main()
