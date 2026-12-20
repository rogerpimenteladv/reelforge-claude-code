"""Audit 6.4.41 code guards: doctor filter coverage, cinema title
validation, builder input==output refusal, -shortest/sub-ms
durations, forged Word revalidation, empty overlay_ass, motion
small-canvas floors."""
import contextlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (audio_mix, broll, cinema, cli, ffmpeg_tools,  # noqa: E402
                       motion, tracking)
from reelforge.core import Word, _collect_words  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Filters the builders emit that doctor used to skip: a build
# missing one passed doctor and died mid-render ("No such filter").
NEW_FILTERS = ("afade anoisesrc anull aresample asetpts bandpass "
               "colorbalance eq format fps gblur highpass hue setpts "
               "setsar sine unsharp volume tpad color").split()
OLD_FILTERS = ("gradients loudnorm sidechaincompress drawtext "
               "subtitles xfade overlay amix adelay concat drawbox "
               "boxblur trim atrim apad scale crop pad split "
               "asplit null").split()


def _graph(command):
    return command[command.index("-filter_complex") + 1]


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


class DoctorFilterTests(unittest.TestCase):
    def _doctor(self, filter_names):
        def fake(cmd, **_kw):
            if "-version" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0, stdout="v1\n", stderr="")
            if "-encoders" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0,
                    stdout=" V..... libx264 x\n A..... aac x\n V..... png x\n V..... mjpeg x\n A..... pcm_s16le x\n V..... libwebp x\n A..... libmp3lame x\n A..... flac x\n A..... libvorbis x\n",
                    stderr="")
            if "-filters" in cmd:
                return subprocess.CompletedProcess(
                    cmd, 0,
                    stdout="".join(f" ... {n} A->A x\n"
                                   for n in filter_names),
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
                code = cli.cmd_doctor(mock.Mock())
        return code, json.loads(buffer.getvalue())

    def test_new_filters_are_real_builder_filters(self):
        # The doctor list must track what builders actually emit,
        # not a wish list: each name appears as a filter token in
        # some builder module.
        sources = "\n".join(
            (ROOT / "src/reelforge" / name).read_text(encoding="utf-8")
            for name in ("ffmpeg_tools.py", "audio_mix.py", "broll.py",
                         "tracking.py", "cinema.py", "styles.py"))
        for name in NEW_FILTERS:
            self.assertRegex(
                sources, rf"\b{name}(?=[=,\[])",
                f"{name} not emitted by any builder")

    def test_doctor_reports_new_filters_present(self):
        code, checks = self._doctor(OLD_FILTERS + NEW_FILTERS)
        self.assertEqual(code, 0, checks["missing"])
        for name in NEW_FILTERS:
            self.assertTrue(checks["capabilities"][name], name)

    def test_doctor_names_each_missing_new_filter(self):
        for missing in NEW_FILTERS:
            names = OLD_FILTERS + [n for n in NEW_FILTERS
                                   if n != missing]
            code, checks = self._doctor(names)
            self.assertEqual(code, 1, missing)
            self.assertIn(missing, checks["missing"])
            self.assertFalse(checks["capabilities"][missing])


class CinemaTitleTests(unittest.TestCase):
    def _plan(self, title="Titulo"):
        return cinema.build_plan(title, templates=["logo-resolve"])

    def test_controls_only_and_surrogate_refused_everywhere(self):
        for bad in ("\x01\x02\x07", " \x1b ", "a\ud800", "\udfff"):
            with self.assertRaisesRegex(ValueError, "cinema title"):
                cinema.build_plan(bad)
            plan = self._plan()
            forged = {**plan, "scenes": [
                {**plan["scenes"][0], "title": bad}]}
            with self.assertRaisesRegex(
                    ValueError, r"cinema scene #0 title"):
                cinema.ffmpeg_filtergraph(forged)
            with self.assertRaisesRegex(
                    ValueError, r"cinema scene #0 title"):
                cinema.html_player(forged)
            with self.assertRaisesRegex(
                    ValueError, "cinema plan title"):
                cinema.html_player({**plan, "title": bad})

    def test_visible_title_with_controls_still_renders(self):
        plan = self._plan("Oi\x01 mundo")
        self.assertIn("text='Oi mundo'",
                      cinema.ffmpeg_filtergraph(plan))
        self.assertIn("Oi", cinema.html_player(plan))


class DistinctOutputTests(unittest.TestCase):
    SLOT = {"start": 0, "end": 2, "asset": "asset.mp4"}

    def _path(self):
        return tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=640, source_height=480)

    def test_every_builder_refuses_input_equal_output(self):
        cases = [
            lambda: ffmpeg_tools.build_render_command("a.mp4", "a.mp4"),
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "./a.mp4"),
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "sub/../a.mp4"),
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "A.MP4"),  # case-insensitive filesystems
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "o.mp4", captions="o.mp4"),
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "o.mp4", overlay_ass="o.mp4"),
            lambda: ffmpeg_tools.build_render_command(
                "a.mp4", "o.mp4", overlay_ass=["x.ass", "o.mp4"]),
            lambda: ffmpeg_tools.extract_audio("a.wav", "a.wav"),
            lambda: ffmpeg_tools.preview_command(
                "a.png", "a.png", at_seconds=1),
            lambda: audio_mix.build_mix_command("v.mp4", "v.mp4"),
            lambda: audio_mix.build_mix_command(
                "v.mp4", "o.mp4", music="o.mp4"),
            lambda: audio_mix.build_mix_command(
                "v.mp4", "o.mp4", cues=[{"at": 0, "path": "o.mp4"}]),
            lambda: broll.build_broll_command(
                "b.mp4", {"slots": [self.SLOT]}, "b.mp4"),
            lambda: broll.build_broll_command(
                "b.mp4", {"slots": [self.SLOT]}, "asset.mp4"),
            lambda: tracking.build_tracked_render_command(
                "v.mp4", "v.mp4", self._path()),
        ]
        for build in cases:
            with self.assertRaisesRegex(ValueError, "must differ from"):
                build()

    def test_nfc_nfd_alias_refused(self):
        nfc = unicodedata.normalize("NFC", "vídeo.mp4")
        nfd = unicodedata.normalize("NFD", "vídeo.mp4")
        self.assertNotEqual(nfc, nfd)
        with self.assertRaisesRegex(ValueError, "must differ from"):
            ffmpeg_tools.build_render_command(nfc, nfd)

    def test_hardlink_and_symlink_alias_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "in.mp4"
            source.write_bytes(b"fake")
            hard = root / "hard.mp4"
            os.link(source, hard)
            with self.assertRaisesRegex(ValueError, "must differ from"):
                ffmpeg_tools.build_render_command(source, hard)
            link = root / "link.mp4"
            try:
                link.symlink_to(source)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "must differ from"):
                ffmpeg_tools.build_render_command(source, link)

    def test_overlong_paths_do_not_crash_distinct_check(self):
        # Path.exists() raises ENAMETOOLONG here; the named
        # command-length refusal must win, not a raw OSError.
        long_dir = "/".join(["a" * 100] * 400)
        with self.assertRaisesRegex(ValueError, "too long|command"):
            ffmpeg_tools.build_render_command(
                f"{long_dir}/in.mp4", f"{long_dir}/out.mp4")

    def test_distinct_paths_still_build(self):
        self.assertEqual(
            ffmpeg_tools.build_render_command("a.mp4", "o.mp4")[-1],
            "o.mp4")
        self.assertEqual(
            audio_mix.build_mix_command(
                "v.mp4", "o.mp4", music="m.mp3",
                cues=[{"at": 0, "kind": "pop"}], duration=10)[-1], "o.mp4")
        self.assertEqual(
            broll.build_broll_command(
                "b.mp4", {"slots": [self.SLOT]}, "o.mp4")[-1], "o.mp4")
        self.assertEqual(
            tracking.build_tracked_render_command(
                "v.mp4", "o.mp4", self._path())[-1], "o.mp4")


class ShortestAndSubMsTests(unittest.TestCase):
    SLOT = {"start": 0, "end": 2, "asset": "asset.mp4"}

    def _path(self):
        return tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=640, source_height=480)

    def test_broll_unknown_duration_never_truncates_picture(self):
        for has_audio in (True, False, None):
            command = broll.build_broll_command(
                "b.mp4", {"slots": [self.SLOT]}, "o.mp4",
                has_audio=has_audio)
            self.assertNotIn("-shortest", command)
            self.assertNotIn("apad", _graph(command))

    def test_broll_known_duration_pads_and_trims(self):
        command = broll.build_broll_command(
            "b.mp4", {"slots": [self.SLOT]}, "o.mp4",
            base_duration=10, has_audio=True)
        self.assertIn("apad,atrim=0:10.000", _graph(command))
        self.assertNotIn("-shortest", command)

    def test_tracking_unknown_duration_never_truncates_picture(self):
        command = tracking.build_tracked_render_command(
            "v.mp4", "o.mp4", self._path())
        self.assertNotIn("-shortest", command)
        self.assertNotIn("apad", _graph(command))

    def test_tracking_known_duration_pads_and_trims(self):
        command = tracking.build_tracked_render_command(
            "v.mp4", "o.mp4", self._path(), duration=10)
        self.assertIn("apad,atrim=0:10.000", _graph(command))

    def test_mix_silent_cues_only_no_shortest(self):
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", has_audio=False,
            cues=[{"at": 0, "kind": "pop"}])
        self.assertNotIn("-shortest", command)

    def test_mix_silent_looping_music_keeps_shortest(self):
        # Music loops forever, so the picture is the shortest
        # stream: -shortest bounds the mix, never truncates video.
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", has_audio=False, music="m.mp3")
        self.assertIn("-shortest", command)

    def test_sub_ms_durations_refused_named(self):
        with self.assertRaisesRegex(ValueError, "base duration.*1ms"):
            broll.build_broll_command(
                "b.mp4", {"slots": [self.SLOT]}, "o.mp4",
                base_duration=0.0009)
        with self.assertRaisesRegex(
                ValueError, "tracking duration.*1ms"):
            tracking.build_tracked_render_command(
                "v.mp4", "o.mp4", self._path(), duration=0.0009)
        with self.assertRaisesRegex(ValueError, "duration"):
            audio_mix.build_mix_command("v.mp4", "o.mp4",
                                        duration=0.0009)

    def test_exactly_one_ms_accepted(self):
        command = tracking.build_tracked_render_command(
            "v.mp4", "o.mp4", self._path(), duration=0.001)
        self.assertIn("atrim=0:0.001", _graph(command))
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", duration=0.001)
        self.assertIn("atrim=0:0.001", _graph(command))


class ForgedWordTests(unittest.TestCase):
    def _forged(self, field, value):
        word = Word("oi", 0.0, 1.0)
        object.__setattr__(word, field, value)
        return word

    def test_forged_fields_revalidated(self):
        cases = [("text", 123), ("text", None), ("text", "x" * 1001),
                 ("text", "a\ud800"), ("start", float("nan")),
                 ("end", float("inf")), ("start", True),
                 ("end", "1"), ("start", -1), ("end", -5),
                 ("start", 2.0), ("end", 7 * 24 * 3600 + 1),
                 ("start", 10 ** 400)]
        for field, value in cases:
            with self.assertRaisesRegex(
                    ValueError, r"words\[0\]", msg=f"{field}={value!r}"):
                _collect_words([self._forged(field, value)])

    def test_word_without_attributes_refused(self):
        with self.assertRaisesRegex(ValueError, r"words\[0\] text"):
            _collect_words([Word.__new__(Word)])

    def test_valid_words_pass(self):
        words = [Word("oi", 0, 1), Word("mundo", 1.0, 2.0)]
        self.assertEqual(_collect_words(words), words)


class EmptyOverlayTests(unittest.TestCase):
    def test_empty_overlay_refused_named(self):
        for overlay in ("", "   ", [""], ["title.ass", ""]):
            with self.assertRaisesRegex(ValueError, r"overlay_ass\[\d\]"):
                ffmpeg_tools.build_filter_graph(overlay_ass=overlay)
            with self.assertRaisesRegex(ValueError, r"overlay_ass\[\d\]"):
                ffmpeg_tools.build_render_command(
                    "a.mp4", "o.mp4", overlay_ass=overlay)

    def test_none_and_empty_list_mean_no_overlay(self):
        for overlay in (None, []):
            graph = ffmpeg_tools.build_filter_graph(overlay_ass=overlay)
            self.assertNotIn("subtitles", graph)


def _final_coords(ass):
    """Final \\pos / \\move destinations (slide-in starts excluded)."""
    coords = [(int(x), int(y)) for x, y in
              re.findall(r"\\pos\((-?\d+),(-?\d+)\)", ass)]
    coords += [(int(x), int(y)) for _x0, _y0, x, y in
               re.findall(r"\\move\((-?\d+),(-?\d+),(-?\d+),(-?\d+)",
                          ass)]
    return coords


class MotionSmallCanvasTests(unittest.TestCase):
    def test_tiny_canvas_refused_named_per_function(self):
        cases = [
            (lambda: motion.lower_third_ass(
                "Nome", "Cargo", width=16, height=16),
             "lower_third_ass needs a canvas of at least 320x240"),
            (lambda: motion.counter_ass(
                "total", 10, width=16, height=16),
             "counter_ass needs a canvas of at least 480x320"),
            (lambda: motion.callout_ass(
                "oi", width=16, height=16),
             "callout_ass needs a canvas of at least 320x240"),
            (lambda: motion.lower_third_ass(
                "Nome", width=319, height=240), "320x240"),
            (lambda: motion.counter_ass(
                "total", 10, width=480, height=319), "480x320"),
            (lambda: motion.callout_ass(
                "oi", width=320, height=239), "320x240"),
        ]
        for build, message in cases:
            with self.assertRaisesRegex(ValueError, re.escape(message)):
                build()

    def test_floor_canvas_final_coords_inside(self):
        cases = [
            (motion.lower_third_ass(
                "Nome Sobrenome", "Cargo importante",
                width=320, height=240), 320, 240),
            (motion.counter_ass(
                "total geral", 1234567.89, decimals=2, prefix="R$ ",
                width=480, height=320), 480, 320),
            (motion.callout_ass(
                "atenção aqui", x=0, y=0, width=320, height=240),
             320, 240),
            (motion.callout_ass(
                "atenção aqui", x=1, y=1, width=320, height=240),
             320, 240),
            (motion.callout_ass("atenção aqui", x=0, y=1), 1080, 1920),
            (motion.lower_third_ass("Nome", "Cargo"), 1080, 1920),
            (motion.counter_ass("total", 10), 1080, 1920),
        ]
        for ass, width, height in cases:
            coords = _final_coords(ass)
            self.assertTrue(coords)
            for x, y in coords:
                self.assertTrue(0 <= x <= width, (x, y, width))
                self.assertTrue(0 <= y <= height, (x, y, height))

    def test_lower_third_plate_inside_floor_canvas(self):
        ass = motion.lower_third_ass(
            "Nome", "Cargo", width=320, height=240)
        plate = re.search(
            r"\\move\(-?\d+,-?\d+,(\d+),(\d+)[^}]*\}m 0 0 l (\d+) 0 "
            r"l \d+ 150", ass)
        self.assertIsNotNone(plate, ass)
        x, y, plate_w = (int(v) for v in plate.groups())
        self.assertLessEqual(x + plate_w, 320)
        self.assertLessEqual(y + 150, 240)

    def test_callout_rings_fully_inside_at_edges(self):
        for x, y in ((0, 0), (1, 0), (0, 1), (1, 1)):
            ass = motion.callout_ass(
                "oi", x=x, y=y, width=320, height=240)
            rings = [(int(a), int(b)) for a, b in
                     re.findall(r"\\pos\((-?\d+),(-?\d+)\)", ass)][:3]
            self.assertEqual(len(rings), 3)
            for cx, cy in rings:
                self.assertTrue(86 <= cx <= 320 - 86, (x, y, cx))
                self.assertTrue(86 <= cy <= 240 - 86, (x, y, cy))


if __name__ == "__main__":
    unittest.main()
