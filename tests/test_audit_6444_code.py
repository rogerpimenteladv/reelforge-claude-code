"""v6.4.44 code audit guards: round-half-even timestamp collapse,
caption line cap, tracking SAR, zero-duration remap, atomic media
symlink refusal, MCP batch cap/nesting, search strip, callout safe
zone, invisible subtitle/brand, doctor null/encoder probe."""
import argparse
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import cli, distribute, ffmpeg_tools, mcp_server, motion  # noqa: E402
from reelforge import prompts, scenes, tracking  # noqa: E402
from reelforge.core import Segment, Word, remap_words, to_ass, to_srt  # noqa: E402
from reelforge.core import to_title_ass  # noqa: E402


def _dialogues(ass):
    return [line for line in ass.splitlines()
            if line.startswith("Dialogue:")]


def _ass_seconds(text):
    hours, minutes, rest = text.split(":")
    return int(hours) * 3600 + int(minutes) * 60 + float(rest)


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


class TimestampCollapseTests(unittest.TestCase):
    def test_ass_half_even_word_still_visible(self):
        # 0.015 and 0.020 both round to 2cs: start == end rendered
        # nothing. Formatted end must be start + 1cs.
        (line,) = _dialogues(to_ass([Word("oi", 0.015, 0.020)]))
        start, end = line.split(",")[1:3]
        self.assertEqual((start, end), ("0:00:00.02", "0:00:00.03"))

    def test_ass_clamped_to_next_word_still_visible(self):
        lines = _dialogues(to_ass(
            [Word("a", 0.015, 0.5), Word("b", 0.020, 1.0)]))
        for line in lines:
            start, end = line.split(",")[1:3]
            self.assertGreater(_ass_seconds(end), _ass_seconds(start),
                               line)

    def test_srt_half_even_cue_still_visible(self):
        # 0.0155/0.0165 both round to 16ms.
        out = to_srt([Word("oi", 0.0155, 0.0165)])
        self.assertIn("00:00:00,016 --> 00:00:00,017", out)

    def test_motion_event_half_even_still_visible(self):
        line = motion._event(0, 0.015, 0.020, "Motion", "oi")
        start, end = line.split(",")[1:3]
        self.assertEqual((start, end), ("0:00:00.02", "0:00:00.03"))
        (first,) = _dialogues(motion.lower_third_ass(
            "Nome", start=0.015, duration=0.005))[:1]
        start, end = first.split(",")[1:3]
        self.assertGreater(_ass_seconds(end), _ass_seconds(start))

    def test_normal_timestamps_unchanged(self):
        (line,) = _dialogues(to_ass([Word("oi", 0, 1)]))
        self.assertIn(",0:00:00.00,0:00:01.00,", line)
        self.assertIn("00:00:00,000 --> 00:00:01,000",
                      to_srt([Word("oi", 0, 1)]))


class CaptionLineCapTests(unittest.TestCase):
    def test_thousand_char_token_refused_naming_word(self):
        with self.assertRaisesRegex(ValueError, "lines.*1000 chars"):
            to_ass([Word("x" * 1000, 0, 2)])

    def test_small_canvas_cap(self):
        with self.assertRaisesRegex(ValueError, "lines.*320x240"):
            to_ass([Word("x" * 500, 0, 2)], width=320, height=240)

    def test_cap_scales_with_height(self):
        # At the 48px floor (6.4.53) ~120 chars wrap to 5 lines:
        # fits the 1920 cap (6) but not 1080 (4).
        self.assertIn("Dialogue", to_ass([Word("x" * 120, 0, 2)]))
        with self.assertRaisesRegex(ValueError, "max 4"):
            to_ass([Word("x" * 120, 0, 2)], width=1080, height=1080)

    def test_existing_long_word_and_normal_captions_pass(self):
        self.assertIn("\\N", to_ass([Word("A" * 60, 0, 1)]))
        words = [Word("uma", 0, 0.4), Word("legenda", 0.4, 0.9),
                 Word("normal", 0.9, 1.4), Word("aqui", 1.4, 1.8)]
        self.assertIn("LEGENDA", to_ass(words))
        self.assertIn("Dialogue", to_ass(words, width=320, height=240))


class TrackingSarTests(unittest.TestCase):
    DETS = [{"t": 0, "x": 400, "y": 100, "w": 100, "h": 100}]

    def test_crop_path_uses_display_dimensions(self):
        path = tracking.crop_path(
            self.DETS, source_width=720, source_height=480,
            sample_aspect_ratio=4 / 3)
        self.assertEqual(path["source"]["width"], 960)
        self.assertEqual(path["source"]["height"], 480)
        self.assertAlmostEqual(
            path["source"]["sample_aspect_ratio"], 4 / 3)
        frame = path["keyframes"][0]
        self.assertLessEqual(frame["x"] + frame["w"], 960)

    def test_crop_path_sar_with_rotation(self):
        path = tracking.crop_path(
            self.DETS, source_width=720, source_height=480,
            rotation=90, sample_aspect_ratio=4 / 3)
        self.assertEqual(
            (path["source"]["width"], path["source"]["height"]),
            (480, 960))
        command = tracking.build_tracked_render_command(
            "in.mp4", "out.mp4", path)
        graph = next(a for a in command if "scale=" in a)
        # Autorotation inverts SAR: normalize height by 1/sar.
        self.assertIn(
            "scale=w=iw:h='max(2,trunc(ih/if(gt(sar,0),sar,1)/2)*2)',setsar=1",
            graph)

    def test_plain_sar_graph_and_square_pixels_unchanged(self):
        path = tracking.crop_path(
            self.DETS, source_width=720, source_height=480,
            sample_aspect_ratio=4 / 3)
        graph = next(a for a in tracking.build_tracked_render_command(
            "in.mp4", "out.mp4", path) if "scale=" in a)
        self.assertIn(
            "scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)':h=ih,setsar=1",
            graph)
        square = tracking.crop_path(
            self.DETS, source_width=720, source_height=480)
        self.assertEqual(square["source"],
                         {"width": 720, "height": 480})

    def test_invalid_sar_refused(self):
        for bad in (0, -1, 17, float("nan"), "4:3", True):
            with self.assertRaisesRegex(
                    ValueError, "sample_aspect_ratio"):
                tracking.crop_path(
                    self.DETS, source_width=720, source_height=480,
                    sample_aspect_ratio=bad)
        forged = tracking.crop_path(
            self.DETS, source_width=720, source_height=480,
            sample_aspect_ratio=2)
        forged["source"]["rotation"] = "90"
        with self.assertRaisesRegex(ValueError, "rotation"):
            tracking.build_tracked_render_command(
                "in.mp4", "out.mp4", forged)

    def test_callout_anchor_sar(self):
        plain = tracking.callout_anchor(
            self.DETS[0], source_width=720, source_height=480)
        stretched = tracking.callout_anchor(
            self.DETS[0], source_width=720, source_height=480,
            sample_aspect_ratio=4 / 3)
        self.assertLess(stretched["x"], plain["x"])

    def test_probe_exposes_sar(self):
        def probe_with(sar):
            payload = {"streams": [{
                "codec_type": "video", "width": 720, "height": 480,
                "sample_aspect_ratio": sar, "duration": "1.0"}],
                "format": {"format_name": "mov,mp4", "duration": "1.0"}}
            completed = subprocess.CompletedProcess(
                [], 0, stdout=json.dumps(payload), stderr="")
            with mock.patch.object(
                    ffmpeg_tools, "require_tool",
                    return_value="ffprobe"), \
                    mock.patch.object(
                        ffmpeg_tools, "_run_ffprobe_capped",
                        return_value=completed.stdout):
                return ffmpeg_tools.probe(__file__)

        self.assertAlmostEqual(
            probe_with("4:3")["sample_aspect_ratio"], 4 / 3, places=5)
        self.assertEqual(probe_with("N/A")["sample_aspect_ratio"], 1.0)
        self.assertEqual(probe_with(None)["sample_aspect_ratio"], 1.0)
        with self.assertRaisesRegex(ValueError, "sample_aspect_ratio"):
            probe_with("100:1")

    def test_cli_tracking_passes_sar(self):
        args = argparse.Namespace(
            action="plan", output=None, detections="d.json",
            source="in.mp4", width=None, height=None, preset="reels",
            dry_run=True)
        info = {"width": 720, "height": 480, "rotation": 0,
                "sample_aspect_ratio": 4 / 3, "video_duration": 10,
                "duration": 10, "has_audio": True}
        with mock.patch.object(cli, "probe", return_value=info), \
                mock.patch.object(
                    cli.tracking_mod, "load_detections",
                    return_value=[{"t": 0}]), \
                mock.patch.object(
                    cli.tracking_mod, "crop_path",
                    return_value={"keyframes": []}) as crop, \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.cmd_tracking(args), 0)
        self.assertAlmostEqual(
            crop.call_args.kwargs["sample_aspect_ratio"], 4 / 3)


class RemapZeroDurationTests(unittest.TestCase):
    def test_zero_word_inside_segment_kept(self):
        (word,) = remap_words([Word("oi", 1, 1)], [Segment(0, 5)])
        self.assertEqual((word.start, word.end), (1.0, 1.01))

    def test_zero_word_clamped_at_segment_edges(self):
        words = remap_words(
            [Word("ini", 0, 0), Word("fim", 5, 5)], [Segment(0, 5)])
        self.assertEqual(
            [(w.start, w.end) for w in words],
            [(0.0, 0.01), (4.99, 5.0)])

    def test_zero_word_outside_segment_still_cut(self):
        self.assertEqual(
            remap_words([Word("fora", 7, 7)], [Segment(0, 5)]), [])
        self.assertEqual(
            remap_words([Word("antes", 0, 0)], [Segment(1, 5)]), [])

    def test_zero_word_offset_and_tiny_segment(self):
        (word,) = remap_words(
            [Word("oi", 6, 6)], [Segment(0, 2), Segment(5, 7)])
        self.assertEqual((word.start, word.end), (3.0, 3.01))
        (tiny,) = remap_words(
            [Word("oi", 1.002, 1.002)], [Segment(1, 1.005)])
        self.assertEqual((tiny.start, tiny.end), (0.0, 0.005))


class AtomicMediaOutputTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "symlink creation needs privilege")
    def test_symlink_output_refused_and_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.mp4"
            real.write_bytes(b"old")
            link = Path(tmp) / "link.mp4"
            link.symlink_to(real)
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                with ffmpeg_tools.atomic_media_output(link) as staging:
                    staging.write_bytes(b"new")
            self.assertTrue(link.is_symlink())
            self.assertEqual(real.read_bytes(), b"old")

    @unittest.skipIf(os.name == "nt", "symlink creation needs privilege")
    def test_symlink_planted_during_render_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real.mp4"
            real.write_bytes(b"old")
            target = Path(tmp) / "out.mp4"
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                with ffmpeg_tools.atomic_media_output(target) as staging:
                    staging.write_bytes(b"new")
                    target.symlink_to(real)
            self.assertTrue(target.is_symlink())
            self.assertEqual(real.read_bytes(), b"old")

    @unittest.skipIf(os.name == "nt", "fifo is posix-only")
    def test_fifo_and_directory_refused_regular_replaced(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo = Path(tmp) / "out.mp4"
            os.mkfifo(fifo)
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                with ffmpeg_tools.atomic_media_output(fifo):
                    pass
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                with ffmpeg_tools.atomic_media_output(Path(tmp)):
                    pass
            target = Path(tmp) / "ok.mp4"
            target.write_bytes(b"old")
            with ffmpeg_tools.atomic_media_output(target) as staging:
                staging.write_bytes(b"new-content")
            self.assertEqual(target.read_bytes(), b"new-content")


class McpBatchTests(unittest.TestCase):
    PING = {"jsonrpc": "2.0", "id": 1, "method": "ping"}

    def test_batch_cap_100(self):
        self.assertEqual(len(mcp_server.handle([self.PING] * 100)), 100)
        response = mcp_server.handle([self.PING] * 101)
        self.assertEqual(response["error"]["code"], -32600)
        self.assertIn("cap 100", response["error"]["message"])

    def test_nested_batch_refused(self):
        response = mcp_server.handle([[self.PING]])
        self.assertEqual(response["error"]["code"], -32600)
        self.assertIn("nested", response["error"]["message"])
        deep = self.PING
        for _ in range(50):
            deep = [deep]
        response = mcp_server.handle([deep])
        self.assertEqual(response["error"]["code"], -32600)

    def test_mixed_batch_with_nested_item_refused(self):
        response = mcp_server.handle([self.PING, [self.PING], self.PING])
        self.assertEqual(response["error"]["code"], -32600)


class SearchStripTests(unittest.TestCase):
    def test_prompts_search_ignores_edge_spaces(self):
        plain = [p["id"] for p in prompts.search_prompts("transcricao")]
        padded = [p["id"]
                  for p in prompts.search_prompts("  transcricao  ")]
        self.assertTrue(plain)
        self.assertEqual(padded, plain)

    def test_prompts_category_ignores_edge_spaces(self):
        plain = [p["id"] for p in prompts.list_prompts("comeco rapido")]
        padded = [p["id"]
                  for p in prompts.list_prompts("  comeco rapido ")]
        self.assertTrue(plain)
        self.assertEqual(padded, plain)

    def test_scenes_search_ignores_edge_spaces(self):
        plain = [s["id"] for s in scenes.search_scenes("camera")]
        padded = [s["id"] for s in scenes.search_scenes("  camera  ")]
        self.assertTrue(plain)
        self.assertEqual(padded, plain)


class CalloutSafeZoneTests(unittest.TestCase):
    def _label(self, ass):
        line = next(line for line in _dialogues(ass)
                    if ",MotionSmall,," in line)
        x, y = (int(v) for v in re.search(
            r"\\pos\((\d+),(\d+)\)", line).groups())
        fs = int(re.search(r"\\fs(\d+)", line).group(1))
        lines = line.split("}", 1)[1].count("\\N") + 1
        return x, y, lines * fs * 1.2

    def test_label_block_above_bottom_safe_zone(self):
        for x, y, width, height in (
                (0.5, 0.9, 1080, 1920), (0.5, 1.0, 1080, 1920),
                (0.0, 0.98, 360, 640), (1.0, 0.85, 1080, 1920),
                (0.5, 0.7, 320, 240), (0.5, 1.0, 320, 240)):
            ass = motion.callout_ass(
                "olhe aqui agora mesmo teste", x=x, y=y,
                width=width, height=height)
            _lx, ly, block_h = self._label(ass)
            self.assertLessEqual(
                ly + block_h / 2, height * 0.78 + 0.01,
                (x, y, width, height, ly, block_h))
            self.assertGreaterEqual(ly - block_h / 2, -0.01)

    def test_multiline_label_block_above_safe_zone(self):
        ass = motion.callout_ass("W" * 80, x=0.5, y=1.0,
                                 width=320, height=240)
        _lx, ly, block_h = self._label(ass)
        self.assertLessEqual(ly + block_h / 2, 240 * 0.78 + 0.01)


class InvisibleSubtitleBrandTests(unittest.TestCase):
    def test_title_invisible_subtitle_brand_omitted(self):
        for invisible in ("\u200b", "   ", "\u0301", "\ufeff"):
            lines = _dialogues(to_title_ass(
                "Titulo", subtitle=invisible, brand=invisible))
            self.assertEqual(len(lines), 1, repr(invisible))
            self.assertIn(",Title,,", lines[0])

    def test_title_visible_subtitle_brand_kept(self):
        lines = _dialogues(to_title_ass(
            "Titulo", subtitle="sub", brand="MARCA"))
        self.assertEqual(len(lines), 3)

    def test_cover_invisible_or_empty_subtitle_omitted(self):
        for subtitle in ("\u200b", "", "   "):
            lines = _dialogues(distribute.cover_ass("Titulo", subtitle))
            self.assertEqual(len(lines), 1, repr(subtitle))
            self.assertIn(",Cover,,", lines[0])
        lines = _dialogues(distribute.cover_ass("Titulo", "sub"))
        self.assertEqual(len(lines), 2)
        self.assertIn(",Sub,,", lines[1])


class DoctorCapabilityTests(unittest.TestCase):
    NEW = ("null", "libwebp", "libmp3lame", "flac", "libvorbis")

    def _doctor(self, encoders, filters):
        def fake(cmd, **_kw):
            if "-version" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="v1\n", stderr="")
            if "-encoders" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="".join(
                        f" V..... {name} x\n" for name in encoders),
                    stderr="")
            if "-filters" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="".join(
                        f" ... {name} A->A x\n" for name in filters),
                    stderr="")
            return subprocess.CompletedProcess(
                cmd, 0, stdout="--enable-libass\n", stderr="")

        def which(name):
            return f"/fake/{name}" if name in {"ffmpeg", "ffprobe"} \
                else None

        with mock.patch.object(cli.shutil, "which", side_effect=which), \
                mock.patch.object(cli.platform, "platform",
                                  return_value="TestOS"), \
                mock.patch.object(cli.subprocess, "Popen", side_effect=_popen_from_run(fake)):
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                cli.cmd_doctor(mock.Mock())
        return json.loads(buffer.getvalue())

    def test_doctor_probes_null_and_audio_webp_encoders(self):
        checks = self._doctor(
            ["libx264", "aac", "png", "mjpeg", "pcm_s16le",
             "libwebp", "libmp3lame", "flac", "libvorbis"],
            ["null"])
        for name in self.NEW:
            self.assertTrue(checks["capabilities"][name], name)
            self.assertNotIn(name, checks["missing"])

    def test_doctor_names_missing_null_and_encoders(self):
        checks = self._doctor(
            ["libx264", "aac", "png", "mjpeg", "pcm_s16le"], [])
        for name in self.NEW:
            self.assertFalse(checks["capabilities"][name], name)
            self.assertIn(name, checks["missing"])


if __name__ == "__main__":
    unittest.main()
