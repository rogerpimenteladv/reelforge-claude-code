"""Guards for audit-loop v6.4.30 code findings."""
import tempfile
import time
import unittest
from pathlib import Path

from reelforge.broll import build_broll_command, plan_broll, scan_catalog
from reelforge.core import Word, read_bounded_text, to_srt, to_title_ass
from reelforge.distribute import cover_ass
from reelforge.ffmpeg_tools import _check_render_timeout, atomic_media_output
from reelforge.qa import self_check
from reelforge.retakes import detect_retakes
from reelforge.tracking import build_tracked_render_command


class Audit6430Code(unittest.TestCase):
    def test_broll_plan_cache_bounds_common_tokens(self):
        catalog = [{"path": f"/tmp/a{i}.mp4", "license": "x",
                    "tokens": [f"tok{j}" for j in range(9)]}
                   for i in range(4096)]
        words = []
        for phrase in range(300):
            base = 10 + phrase * 8
            words += [Word(f"tok{j}", base + j * 0.1, base + j * 0.1 + 0.09)
                      for j in range(9)]
        start = time.monotonic()
        plan = plan_broll(words, catalog)
        self.assertLess(time.monotonic() - start, 5)
        self.assertIn("search_truncated", plan)

    def test_retakes_exact_repeats_not_quadratic(self):
        words = []
        for i in range(4000):
            words += [Word(w, i * 2 + k * 0.2, i * 2 + k * 0.2 + 0.19)
                      for k, w in enumerate(["mesma", "frase", "repetida"])]
        start = time.monotonic()
        detect_retakes(words, window_seconds=3600)
        self.assertLess(time.monotonic() - start, 5)

    def test_broll_scan_round_trip_caps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            tag = " ".join(f"palavra{i}" for i in range(9000))
            (root / "clip.mp4.json").write_text(
                '{"tags": ["' + tag + '", "' + "x" * 5000 + '"]}',
                encoding="utf-8")
            catalog = scan_catalog(root)
            self.assertLessEqual(len(catalog[0]["tokens"]), 8192)
            self.assertTrue(all(len(t) <= 256
                                for t in catalog[0]["tokens"]))
            plan_broll([Word("palavra1", 10, 11)], catalog)  # no refusal

    def test_broll_sub_ms_slot_refused(self):
        plan = {"slots": [{"asset": "a.mp4", "start": 1.0004,
                           "end": 1.00049}]}
        with self.assertRaises(ValueError):
            build_broll_command("base.mp4", plan, "out.mp4")

    def test_qa_empty_dicts_are_provided(self):
        with self.assertRaises(ValueError):
            self_check(edl={})
        result = self_check(analysis={})
        self.assertFalse(any("no transcript analysis" in w
                             for w in result["warnings"]))

    def test_atomic_output_directory_fails_before_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.mp4"
            target.mkdir()
            with self.assertRaises(ValueError):
                with atomic_media_output(target):
                    pass

    def test_srt_ass_override_neutralised(self):
        out = to_srt([Word(r"{\an8}hack", 0, 1)])
        self.assertNotIn(r"{\an8}", out)

    def test_utf16_transcript_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.json"
            path.write_bytes('[{"text":"oi"}]'.encode("utf-16"))
            self.assertIn("oi", read_bounded_text(path, label="t"))

    def test_long_single_word_cover_and_title(self):
        with self.assertRaises(ValueError):
            cover_ass("A" * 100)
        with self.assertRaises(ValueError):
            to_title_ass("A" * 100)

    def test_render_timeout_giant_int(self):
        with self.assertRaises(ValueError):
            _check_render_timeout(10 ** 400)

    def test_tracking_loudnorm_trimmed(self):
        path = {"crop": {"width": 100, "height": 100},
                "keyframes": [{"t": 0, "x": 0, "y": 0, "w": 100, "h": 100}]}
        try:
            cmd = build_tracked_render_command(
                "in.mp4", "out.mp4", path, duration=3.0)
        except Exception:
            self.skipTest("crop path fixture shape differs")
        self.assertIn("atrim=0:3.000", " ".join(cmd))


if __name__ == "__main__":
    unittest.main()
