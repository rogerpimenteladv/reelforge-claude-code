"""Guards for the v6.4.26 code-modules audit fixes."""
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))

from reelforge import (audio_mix, broll, cinema, distribute, mcp_server,
                       motion, three_d, tracking, voice)
from reelforge.core import Word


class Modules6426(unittest.TestCase):
    def test_plan_broll_indexed_not_quadratic(self):
        catalog = [{"path": f"assets/a{i}.mp4", "tokens": [f"token{i}"],
                    "license": "x"} for i in range(20000)]
        words = [Word("token19999 agora", i * 8.0, i * 8.0 + 1)
                 for i in range(200)]
        start = time.time()
        plan = broll.plan_broll(words, catalog)
        self.assertLess(time.time() - start, 3)
        self.assertTrue(plan["slots"][0]["asset"].endswith("a19999.mp4"))

    def test_tracking_detect_refuses_playlist_and_empty_cascade(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.mp4"
            src.write_bytes(b"x")
            fake = mock.MagicMock()
            fake.CascadeClassifier.return_value = mock.MagicMock(
                **{"empty.return_value": False})
            with mock.patch("reelforge.ffmpeg_tools.probe",
                            return_value={"format_name": "hls"}), \
                    mock.patch.dict(sys.modules, {"cv2": fake}):
                with self.assertRaises(ValueError):
                    tracking.detect_faces_opencv(src)
            fake.CascadeClassifier.return_value = mock.MagicMock(
                **{"empty.return_value": True})
            with mock.patch("reelforge.ffmpeg_tools.probe",
                            return_value={"format_name": "mov,mp4"}), \
                    mock.patch.dict(sys.modules, {"cv2": fake}):
                with self.assertRaises(RuntimeError):
                    tracking.detect_faces_opencv(src)

    def test_voice_case_collision_and_path_output(self):
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample="input/sample.wav",
                                script="ola mundo teste",
                                output=Path("work/VOICE-000.wav"))
        plan = voice.provider_plan("xtts", sample="input/sample.wav",
                                   script="ola mundo teste",
                                   output=Path("output/voice.wav"))
        self.assertEqual(plan["output"], "output/voice.wav")

    def test_voice_qa_fifo_does_not_block(self):
        if not hasattr(os, "mkfifo"):
            self.skipTest("no mkfifo")
        with tempfile.TemporaryDirectory() as tmp:
            fifo = Path(tmp) / "sample.wav"
            os.mkfifo(fifo)
            errors = []

            def run():
                try:
                    voice.analyze_wav_sample(fifo)
                except Exception as error:  # noqa: BLE001
                    errors.append(error)

            thread = threading.Thread(target=run, daemon=True)
            thread.start()
            thread.join(3)
            self.assertFalse(thread.is_alive())
            self.assertTrue(errors)

    def test_kinetic_empty_refused(self):
        with self.assertRaises(ValueError):
            motion.kinetic_typography_ass([])

    def test_broll_sidecar_types_and_asset_whitelist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            (root / "clip.mp4.json").write_text(json.dumps(
                {"title": {"x": 1}, "tags": [{"y": 2}],
                 "license": {"z": 3}}), encoding="utf-8")
            catalog = broll.scan_catalog(root)
            self.assertIn("sidecar_error", catalog[0])
        plan = {"slots": [{"asset": "notes.txt", "start": 0, "end": 1}]}
        with self.assertRaises(ValueError):
            broll.build_broll_command("base.mp4", plan, "out.mp4")
        plan = {"slots": [{"asset": "evil.m3u8", "start": 0, "end": 1}]}
        with self.assertRaises(ValueError):
            broll.build_broll_command("base.mp4", plan, "out.mp4")
        plan = {"slots": [{"asset": "a.mp4", "start": 0, "end": 1,
                           "mode": ["pip"]}]}
        with self.assertRaises(ValueError):
            broll.build_broll_command("base.mp4", plan, "out.mp4")

    def test_path_and_unhashable_api(self):
        plan = cinema.build_plan("Produto", ["morph-blob-hero"])
        cmd = cinema.render_command(plan, Path("out.mp4"))
        self.assertIn("out.mp4", cmd[-1])
        with self.assertRaises(ValueError):
            audio_mix.build_mix_command(
                "in.mp4", "out.mp4",
                cues=[{"kind": ["pop"], "at": 1}])

    def test_mcp_rejects_extra_args(self):
        for tool in mcp_server.TOOLS:
            self.assertFalse(tool["inputSchema"]["additionalProperties"])
        with self.assertRaises(ValueError):
            mcp_server.call_tool("reelforge_cinema_plan",
                                 {"templates": ["morph-blob-hero"],
                                  "seconds_each": 99})

    def test_three_d_accent_and_distribute_niche(self):
        with self.assertRaises(ValueError):
            three_d.three_scene_html("x", accent="gold")
        words = [Word("dinheiro", 0, 1), Word("empresa", 1, 2),
                 Word("imposto", 2, 3), Word("lucro", 3, 4)]
        pack = distribute.seo_pack(words, niche="advocacia tributária")
        self.assertIn("advocacia", pack["seo_keywords"])
        self.assertTrue(any("advocacia" in h
                            for h in pack["hashtags_exactly_5"]))
        self.assertIn("advocacia tributária", pack["caption_skeleton"])

    def test_huge_int_overflow_is_value_error(self):
        with self.assertRaises(ValueError):
            audio_mix.build_mix_command("in.mp4", "out.mp4",
                                        music_volume=10 ** 400)
        with self.assertRaises(ValueError):
            broll.plan_broll([], [], every_seconds=10 ** 400)


if __name__ == "__main__":
    unittest.main()
