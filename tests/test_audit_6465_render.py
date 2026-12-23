"""Loop guards v6.4.65, render front (front 7).

Real-render findings: a mono source rendered mono and later forced
the stereo music mix down to mono; the progress bar sat at ih-10,
inside the bottom platform-UI zone; cinema template descriptions
promised a blob morph / drawn mark the gradient+title render does
not deliver; a render of a silent source gave no warning (cinema
already warned).
"""
import contextlib
import io
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from reelforge import cinema  # noqa: E402
from reelforge.core import PRESETS, Segment  # noqa: E402
from reelforge.ffmpeg_tools import (  # noqa: E402
    SAFE_ZONE_BOTTOM_FRACTION,
    STEREO_AUDIO_FILTER,
    build_filter_graph,
    build_render_command,
    run_render,
)


class StereoRenderTests(unittest.TestCase):
    def test_graph_forces_stereo_layout(self):
        graph = build_filter_graph(edited_duration=4.0)
        self.assertIn(f",{STEREO_AUDIO_FILTER}[aout]", graph)
        self.assertEqual(STEREO_AUDIO_FILTER,
                         "aformat=channel_layouts=stereo")

    def test_graph_forces_stereo_with_segments_and_no_loudnorm(self):
        graph = build_filter_graph(
            segments=[Segment(0.0, 2.0), Segment(3.0, 5.0)],
            loudnorm=False)
        self.assertIn(f",{STEREO_AUDIO_FILTER}[aout]", graph)

    def test_no_audio_no_stereo_filter(self):
        graph = build_filter_graph(has_audio=False)
        self.assertNotIn(STEREO_AUDIO_FILTER, graph)
        self.assertNotIn("[aout]", graph)

    def test_command_encodes_two_channels(self):
        command = build_render_command("in.mp4", "out.mp4")
        index = command.index("-ac")
        self.assertEqual(command[index + 1], "2")


class ProgressBarSafeZoneTests(unittest.TestCase):
    def test_bar_ends_at_safe_zone_bottom_every_preset(self):
        for preset, (_width, height) in PRESETS.items():
            with self.subTest(preset=preset):
                graph = build_filter_graph(
                    preset=preset, progress_bar=True,
                    edited_duration=12.0)
                track = re.search(r"drawbox=x=0:y=(\d+):w=iw:h=10",
                                  graph)
                strip = re.search(r"overlay=x='[^']+':y=(\d+)", graph)
                self.assertIsNotNone(track, graph)
                self.assertIsNotNone(strip, graph)
                # Track and growing strip share one y, and the
                # 10px bar ends at/above the safe-zone bottom
                # (78% of height), never at ih-10 under the UI.
                self.assertEqual(track.group(1), strip.group(1))
                y = int(track.group(1))
                self.assertLessEqual(
                    y + 10, height * SAFE_ZONE_BOTTOM_FRACTION)
                self.assertLess(y, height - 10)


class SilentRenderWarningTests(unittest.TestCase):
    def test_silent_source_warns_on_stderr(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            command = build_render_command(
                "in.mp4", "out.mp4", has_audio=False)
        self.assertIn("warning: render source has no audio track",
                      stderr.getvalue())
        self.assertIn("silent", stderr.getvalue())
        self.assertNotIn("[aout]", command)

    def test_audible_source_does_not_warn(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            build_render_command("in.mp4", "out.mp4", has_audio=True)
        self.assertEqual(stderr.getvalue(), "")


class CinemaDescriptionTests(unittest.TestCase):
    def test_descriptions_match_gradient_title_render(self):
        morph = cinema.TEMPLATES["morph-blob-hero"][0]
        logo = cinema.TEMPLATES["logo-resolve"][0]
        for description in (morph, logo):
            self.assertIn("gradient", description)
            self.assertIn("title", description)
        # The undelivered promises are gone, named as absent.
        self.assertNotIn("morphs into", morph)
        self.assertNotIn("letterforms resolve", morph)
        self.assertNotIn("draws itself", logo)
        self.assertNotIn("letters stagger in", logo)
        self.assertIn("no blob morph", morph)
        self.assertIn("no drawn mark", logo)

    def test_template_count_and_plan_descriptions_unchanged(self):
        self.assertEqual(len(cinema.TEMPLATES), 52)
        plan = cinema.build_plan(
            "Produto", ["morph-blob-hero", "logo-resolve"], 2.0)
        self.assertEqual(
            [scene["description"] for scene in plan["scenes"]],
            [cinema.TEMPLATES["morph-blob-hero"][0],
             cinema.TEMPLATES["logo-resolve"][0]])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "ffmpeg/ffprobe not on PATH")
class RealRenderStereoTests(unittest.TestCase):
    """End-to-end: mono in -> stereo out; stereo image preserved."""

    def _make_source(self, path, audio_filter):
        subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-y",
             "-f", "lavfi", "-i",
             "testsrc=size=320x568:rate=10:duration=0.6",
             "-f", "lavfi", "-i",
             "aevalsrc=sin(2*PI*440*t)|0:s=48000:d=0.6:c=stereo",
             "-filter_complex", f"[1:a]{audio_filter}[a]",
             "-map", "0:v", "-map", "[a]",
             "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)],
            check=True)

    def _channels(self, path):
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0",
             "-show_entries", "stream=channels", "-of", "json",
             str(path)],
            check=True, capture_output=True, text=True)
        return json.loads(probe.stdout)["streams"][0]["channels"]

    def _channel_mean_db(self, path, channel):
        index = 0 if channel == "left" else 1
        proc = subprocess.run(
            ["ffmpeg", "-nostdin", "-i", str(path),
             "-af", f"pan=mono|c0=c{index},volumedetect",
             "-f", "null", "-"],
            capture_output=True, text=True)
        match = re.search(r"mean_volume:\s*(-?[\d.]+) dB", proc.stderr)
        self.assertIsNotNone(match, proc.stderr)
        return float(match.group(1))

    def _render(self, tmp, audio_filter):
        source = pathlib.Path(tmp) / "in.mp4"
        output = pathlib.Path(tmp) / "out.mp4"
        self._make_source(source, audio_filter)
        command = build_render_command(
            source, output, fps=10, edited_duration=0.6,
            loudnorm=False, crf=28)
        run_render(command, output)
        return output

    def test_mono_source_renders_stereo(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self._render(
                tmp, "aformat=channel_layouts=mono")
            self.assertEqual(self._channels(output), 2)
            # Mono duplicated: both ears carry the tone.
            self.assertGreater(
                self._channel_mean_db(output, "right"), -40.0)

    def test_stereo_image_is_not_collapsed(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = self._render(
                tmp, "aformat=channel_layouts=stereo")
            self.assertEqual(self._channels(output), 2)
            left = self._channel_mean_db(output, "left")
            right = self._channel_mean_db(output, "right")
            # Left-only tone stays left-only (pan c1=c0 would not).
            self.assertGreater(left, right + 30.0)


if __name__ == "__main__":
    unittest.main()
