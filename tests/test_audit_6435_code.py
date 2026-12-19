"""Audit v6.4.35 (code front) regression guards.

Pins: short-audio render no longer discarded by verify (apad+atrim
in render/tracking/mix/broll graphs, verify only fails when audio
OUTLIVES video), broll render with zero matched assets refused and
partial-unmatched warned with counts, Windows command-line ceiling
in every builder (filter scripts discarded on refusal), hook_first_3s
and QA detail truncation, voice NFC/NFD + hardlink collisions,
small-canvas motion geometry, tracking detect --dry-run validation,
preview 7-day cap, forged boolean flags and cue-sheet validation.
"""
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
import warnings
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (  # noqa: E402
    audio_mix, broll, cinema, cli, core, ffmpeg_tools, motion, qa,
    tracking, voice,
)
from reelforge.core import Word, analyze_transcript  # noqa: E402

LONG = "/".join(["a" * 100] * 320) + "/x.mp4"  # >30k chars, legal parts
SLOT = {"start": 0.0, "end": 1.0, "asset": "assets/broll/clip.mp4"}


def _graph(command):
    return " ".join(command)


class ShortAudioTests(unittest.TestCase):
    def test_verify_allows_short_audio_rejects_long(self):
        base = {"has_video": True, "width": 1080, "has_audio": True,
                "video_duration": 10.0, "duration": 10.0}
        with mock.patch.object(cli, "probe",
                               return_value={**base,
                                             "audio_duration": 2.0}):
            self.assertEqual(cli._verify_video_output("o.mp4")["width"],
                             1080)
        with mock.patch.object(cli, "probe",
                               return_value={**base,
                                             "audio_duration": 11.0}):
            with self.assertRaises(ValueError):
                cli._verify_video_output("o.mp4")

    def test_apad_atrim_in_every_audio_chain(self):
        graph = ffmpeg_tools.build_filter_graph(edited_duration=12.0)
        self.assertIn("apad,atrim=0:12.000", graph)
        graph = ffmpeg_tools.build_filter_graph(
            edited_duration=12.0, loudnorm=False)
        self.assertIn("apad,atrim=0:12.000", graph)
        path = tracking.crop_path(
            [{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}],
            source_width=1080, source_height=1920)
        cmd = tracking.build_tracked_render_command(
            "v.mp4", "o.mp4", path, duration=9.0)
        self.assertIn("apad,atrim=0:9.000", _graph(cmd))
        cmd = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", music="m.mp3", duration=9.0)
        self.assertIn("apad,atrim=0:9.000", _graph(cmd))
        cmd = broll.build_broll_command(
            "base.mp4", {"slots": [SLOT]}, "o.mp4",
            base_duration=9.0, has_audio=True)
        self.assertIn("apad,atrim=0:9.000", _graph(cmd))
        self.assertIn("[aout]", cmd)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "ffmpeg/ffprobe required")
    def test_short_audio_source_renders_rc0(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "short-audio.mp4"
            out = Path(tmp) / "out.mp4"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel",
                 "error", "-y",
                 "-f", "lavfi", "-i",
                 "testsrc=size=320x568:rate=10:duration=3",
                 "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                 "-map", "0:v", "-map", "1:a", "-t", "3",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p",
                 "-c:a", "aac", str(src)],
                check=True, stdin=subprocess.DEVNULL)
            info = ffmpeg_tools.probe(src)
            self.assertLess(info["audio_duration"],
                            info["video_duration"] - 0.25)
            with redirect_stdout(io.StringIO()), \
                    redirect_stderr(io.StringIO()):
                rc = cli.main(["render", str(src), str(out),
                               "--fps", "5"])
            self.assertEqual(rc, 0)
            self.assertTrue(out.is_file() and out.stat().st_size > 0)
            done = ffmpeg_tools.probe(out)
            self.assertAlmostEqual(done["audio_duration"],
                                   done["video_duration"], delta=0.25)


class BrollAssetTests(unittest.TestCase):
    def test_zero_matched_refused(self):
        for plan in ({"slots": []},
                     {"slots": [{"start": 0, "end": 1, "asset": None}]},
                     {"slots": [{"start": 0, "end": 1}]}):
            with self.assertRaises(ValueError) as ctx:
                broll.build_broll_command("base.mp4", plan, "o.mp4")
            self.assertIn("no slot with an asset", str(ctx.exception))

    def test_partial_unmatched_warns_with_count(self):
        plan = {"slots": [SLOT, {"start": 2, "end": 3, "asset": None}]}
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            broll.build_broll_command("base.mp4", plan, "o.mp4")
        self.assertTrue(any("1 of 2" in str(w.message)
                            for w in caught), caught)


class CommandLengthTests(unittest.TestCase):
    def test_every_builder_refuses_overlong_command(self):
        path = tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=1920, source_height=1080)
        builders = [
            lambda: ffmpeg_tools.build_render_command(
                LONG, "o.mp4", edited_duration=1.0),
            lambda: tracking.build_tracked_render_command(
                LONG, "o.mp4", path, duration=1.0),
            lambda: ffmpeg_tools.extract_audio(LONG, "o.wav"),
            lambda: ffmpeg_tools.preview_command(
                LONG, "f.png", at_seconds=1),
            lambda: cinema.render_command(
                cinema.build_plan("Oi", ["morph-blob-hero"], 1.0),
                LONG.replace(".mp4", ".mp4")),
            lambda: audio_mix.synth_sfx_command(
                "pop", LONG.replace(".mp4", ".wav")),
            lambda: audio_mix.build_mix_command(
                LONG, "o.mp4", music="m.mp3", duration=1.0),
            lambda: broll.build_broll_command(
                LONG, {"slots": [SLOT]}, "o.mp4"),
            lambda: voice.provider_plan(
                "xtts", sample=LONG.replace(".mp4", ".wav"),
                script="Oi."),
        ]
        for build in builders:
            with self.assertRaises(ValueError) as ctx:
                build()
            self.assertIn("Windows command-line limit",
                          str(ctx.exception))

    def test_refusal_discards_pending_filter_script(self):
        before = len(core._FILTER_SCRIPTS)
        # Many segments -> graph goes to a filter script; the long
        # source path then trips the ceiling and must unregister it.
        segments = [core.Segment(i * 0.1, i * 0.1 + 0.05)
                    for i in range(200)]
        with self.assertRaises(ValueError):
            ffmpeg_tools.build_render_command(
                LONG, "o.mp4", segments=segments,
                edited_duration=10.0)
        self.assertEqual(len(core._FILTER_SCRIPTS), before)


class HookTruncationTests(unittest.TestCase):
    def test_hook_capped_words_and_chars(self):
        words = [Word(f"palavra{i}", i * 0.01, i * 0.01 + 0.005)
                 for i in range(200)]
        words.append(Word("fim", 10.0, 10.5))
        hook = analyze_transcript(words)["hook_first_3s"]
        self.assertLessEqual(len(hook), 520)
        self.assertIn("[truncated]", hook)
        long_words = [Word("x" * 900, 0.0, 0.5), Word("y" * 900, 0.6, 1.0),
                      Word("fim", 10.0, 10.5)]
        hook = analyze_transcript(long_words)["hook_first_3s"]
        self.assertLessEqual(len(hook), 520)
        self.assertIn("[truncated]", hook)

    def test_qa_detail_truncated(self):
        report = qa.self_check(analysis={
            "hook_first_3s": "h" * 5000, "words_per_minute": 160,
            "filler_words": {}})
        for check in report["checks"]:
            self.assertLessEqual(len(check["detail"]), 520)
        self.assertTrue(any("[truncated]" in c["detail"]
                            for c in report["checks"]))


class VoiceCollisionTests(unittest.TestCase):
    def test_nfc_nfd_collision_refused(self):
        nfc = unicodedata.normalize("NFC", "amostra-é.wav")
        nfd = unicodedata.normalize("NFD", "amostra-é.wav")
        self.assertNotEqual(nfc, nfd)
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample=nfc, script="Oi.",
                                output=nfd)
        with self.assertRaises(ValueError):
            voice.provider_plan("xtts", sample=nfd, script="Oi.",
                                output=nfc)

    def test_hardlink_alias_of_sample_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = Path(tmp) / "sample.wav"
            sample.write_bytes(b"RIFF")
            alias = Path(tmp) / "alias.wav"
            try:
                os.link(sample, alias)
            except OSError:
                self.skipTest("hardlinks unavailable")
            with self.assertRaises(ValueError) as ctx:
                voice.provider_plan("xtts", sample=str(sample),
                                    script="Oi.", output=str(alias))
            self.assertIn("same file", str(ctx.exception))


class MotionGeometryTests(unittest.TestCase):
    def test_lower_third_plate_scales_to_small_canvas(self):
        ass = motion.lower_third_ass("Roger Pimentel", "Advocacia",
                                     width=360, height=640)
        plate = re.search(r"m 0 0 l (\d+) 0 l (\d+) 150", ass)
        x = int(re.search(r"\\move\(-?\d+,\d+,(\d+),\d+,0,450\)",
                          ass).group(1))
        self.assertLessEqual(x + int(plate.group(1)), 360)

    def test_callout_label_clamped_at_edges(self):
        for x, y in ((0.0, 0.5), (1.0, 0.5), (0.5, 0.98), (0.0, 0.98)):
            ass = motion.callout_ass("atenção aqui agora", x=x, y=y,
                                     width=360, height=640)
            label = [ln for ln in ass.splitlines()
                     if ",MotionSmall,," in ln][-1]
            lx, ly = (int(v) for v in re.search(
                r"\\pos\((\d+),(\d+)\)", label).groups())
            fs = int(re.search(r"\\fs(\d+)", label).group(1))
            text = label.split("}", 1)[1]
            half = len(text) * 0.55 * fs / 2
            self.assertGreaterEqual(lx - half, -1, (x, y, label))
            self.assertLessEqual(lx + half, 361, (x, y, label))
            self.assertTrue(0 <= ly <= 640, (x, y, label))


class TrackingDetectDryRunTests(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_dry_run_validates_source_before_print(self):
        rc, out, _ = self._run(
            ["tracking", "detect", "--source", "https://x/v.mp4",
             "--dry-run"])
        self.assertNotEqual(rc, 0)
        self.assertNotIn("would detect", out)
        rc, out, _ = self._run(
            ["tracking", "detect", "--source", "missing-6435.mp4",
             "--dry-run"])
        self.assertNotEqual(rc, 0)
        self.assertNotIn("would detect", out)
        with tempfile.TemporaryDirectory() as tmp:
            rc, out, _ = self._run(
                ["tracking", "detect", "--source", tmp, "--dry-run"])
            self.assertNotEqual(rc, 0)
            self.assertNotIn("would detect", out)
            src = Path(tmp) / "v.mp4"
            src.write_bytes(b"x")
            rc, out, _ = self._run(
                ["tracking", "detect", "--source", str(src),
                 "--dry-run"])
            self.assertEqual(rc, 0)
            self.assertIn("would detect", out)


class PreviewCapTests(unittest.TestCase):
    def test_preview_command_7_day_cap(self):
        cmd = ffmpeg_tools.preview_command("in.mp4", "f.png",
                                           at_seconds=7 * 24 * 3600)
        self.assertIn("-ss", cmd)
        with self.assertRaises(ValueError):
            ffmpeg_tools.preview_command(
                "in.mp4", "f.png", at_seconds=7 * 24 * 3600 + 1)

    def test_preview_cli_parse_cap(self):
        # Probe is mocked to an unknown-duration video: the CLI parse
        # itself must refuse >7d, not rely on the duration check.
        info = {"has_video": True, "width": 1080, "height": 1920,
                "video_duration": 0, "duration": 0, "has_audio": False}
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(cli, "probe", return_value=info), \
                redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(["preview", "in.mp4", "--times",
                           str(7 * 24 * 3600 + 60)])
        self.assertNotEqual(rc, 0)
        self.assertIn("7d", err.getvalue())


class ForgedBooleanTests(unittest.TestCase):
    def test_boolean_flags_must_be_bool(self):
        path = tracking.crop_path(
            [{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}],
            source_width=1080, source_height=1920)
        words = [Word("oi", 0.0, 0.4), Word("tudo", 0.5, 0.9)]
        calls = [
            lambda: ffmpeg_tools.build_filter_graph(progress_bar="yes"),
            lambda: ffmpeg_tools.build_filter_graph(loudnorm=1),
            lambda: ffmpeg_tools.build_filter_graph(has_audio="false"),
            lambda: ffmpeg_tools.build_render_command(
                "in.mp4", "o.mp4", progress_bar=1),
            lambda: ffmpeg_tools.preview_command(
                "in.mp4", "f.png", at_seconds=1, safe_zones="yes"),
            lambda: audio_mix.build_mix_command(
                "v.mp4", "o.mp4", music="m.mp3", has_audio="false"),
            lambda: tracking.build_tracked_render_command(
                "v.mp4", "o.mp4", path, has_audio=0),
            lambda: broll.build_broll_command(
                "base.mp4", {"slots": [SLOT]}, "o.mp4", has_audio="yes"),
            lambda: core.build_edl(words, source="v.mp4",
                                   punch_in="yes"),
            lambda: core.to_ass(words, highlight="false"),
        ]
        for call in calls:
            with self.assertRaises(ValueError) as ctx:
                call()
            self.assertIn("boolean", str(ctx.exception))

    def test_cue_sheet_index_and_sfx_validated(self):
        def plan(scene):
            return {"scenes": [scene]}
        good = {"start": 0.0, "index": 0, "sfx": "whoosh"}
        self.assertEqual(len(audio_mix.cue_sheet_from_studio(
            plan(good))), 1)
        for scene in ({**good, "index": -1}, {**good, "index": True},
                      {**good, "index": 1.5}, {**good, "index": "0"},
                      {**good, "sfx": 123}, {**good, "sfx": ["whoosh"]}):
            with self.assertRaises(ValueError):
                audio_mix.cue_sheet_from_studio(plan(scene))


if __name__ == "__main__":
    unittest.main()
