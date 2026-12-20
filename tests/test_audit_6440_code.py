"""Audit 6.4.40 code guards: approval stale-frame source deletion,
motion literal backslash-N / callout escape slicing, CMX record-zero,
crop_path cap, dry-run directory output, forged studio job type."""
import inspect
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import cli  # noqa: E402
from reelforge.motion import (bar_chart_ass, callout_ass, counter_ass,  # noqa: E402
                              lower_third_ass)
from reelforge.qa import export_cmx3600, self_check  # noqa: E402
from reelforge.tracking import crop_path  # noqa: E402


def run_main(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class ApprovalStaleFrameTests(unittest.TestCase):
    def test_source_named_like_stale_frame_is_refused_not_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            frames = root / "sheet-frames"
            frames.mkdir()
            source = frames / "cut-100.jpg"
            source.write_bytes(b"fake-video")
            edl = root / "edl.json"
            edl.write_text(json.dumps({
                "source": str(source), "source_duration": 10,
                "segments": [{"start": 0.0, "end": 1.0}]}),
                encoding="utf-8")
            with mock.patch.object(
                    cli, "probe",
                    return_value={"width": 1080, "height": 1920,
                                  "duration": 10.0, "has_video": True}):
                code, _out, err = run_main([
                    "approval", "--source", str(source),
                    "--edl", str(edl), "-o", str(root / "sheet.html")])
            self.assertNotEqual(code, 0, err)
            self.assertTrue(source.exists())


class MotionEscapeTests(unittest.TestCase):
    def test_literal_backslash_n_stays_inert(self):
        for ass in (lower_third_ass(r"a\Nb"), counter_ass(r"a\Nb", 10),
                    bar_chart_ass(r"a\Nb", [(r"x\Ny", 1)])):
            self.assertIn("⧵N", ass)
            self.assertNotIn(r"A\NB", ass)
            self.assertNotIn(r"X\NY", ass)

    def test_callout_never_slices_escape(self):
        ass = callout_ass("A" * 31 + "{" + "B" * 40, width=360)
        self.assertIn(r"\{", ass)
        dialogue = [line for line in ass.splitlines()
                    if "MotionSmall" in line][-1]
        self.assertNotIn(r"\N{", dialogue)
        self.assertEqual(callout_ass("{" * 80).count(r"\{"), 80)


class CmxRecordZeroTests(unittest.TestCase):
    def test_subframe_timeline_event_refused(self):
        with self.assertRaises(ValueError):
            export_cmx3600({
                "source": "a.mp4", "source_duration": 10,
                "segments": [{"start": float(i), "end": i + 0.02}
                             for i in range(3)]})


class CropPathCapTests(unittest.TestCase):
    def test_infinite_generator_hits_cap(self):
        def gen():
            i = 0
            while True:
                yield {"t": float(i), "x": 0, "y": 0, "w": 10, "h": 10}
                i += 1
        with self.assertRaises(ValueError):
            crop_path(gen(), source_width=1080, source_height=1920)

    def test_non_iterable_named(self):
        with self.assertRaises(TypeError) as ctx:
            crop_path(123, source_width=1080, source_height=1920)
        self.assertIn("detections", str(ctx.exception))


class DryRunDirectoryOutputTests(unittest.TestCase):
    def test_directory_outputs_refused_on_dry_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "src.mp4"
            source.write_bytes(b"x")
            for name, argv in (
                    ("out.wav", ["mix", "sfx", "--kind", "pop", "-o"]),
                    ("player.html", ["cinema", "player", "-o"]),
                    ("out.mp4", ["cinema", "render", "-o"]),
                    ("audio.wav", ["extract-audio", str(source)])):
                target = root / name
                target.mkdir()
                code, _out, err = run_main(
                    argv + [str(target), "--dry-run"])
                self.assertNotEqual(code, 0, f"{argv}: {err}")

    def test_broll_tracking_mix_dry_run_checks_wired(self):
        self.assertIn('label="broll output"',
                      inspect.getsource(cli.cmd_broll))
        self.assertIn('label="tracking output"',
                      inspect.getsource(cli.cmd_tracking))
        self.assertIn('label="mix output"',
                      inspect.getsource(cli.cmd_mix))


class ForgedJobTests(unittest.TestCase):
    def test_unhashable_job_named_value_error(self):
        with self.assertRaises(ValueError) as ctx:
            self_check(studio={"scenes": [{"job": []}]})
        self.assertIn("studio scene job", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
