"""Audit 6.4.25 module fixes: whitelist inputs, caps, forged plans."""

import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (  # noqa: E402
    audio_mix, broll, cinema, mcp_server, motion, qa, retakes, scenes,
    tracking, voice,
)


def assert_every_input_whitelisted(case, command):
    inputs = [i for i, token in enumerate(command) if token == "-i"]
    case.assertTrue(inputs)
    for pos in inputs:
        window = command[max(0, pos - 8):pos]
        case.assertIn("-protocol_whitelist", window, command)
        case.assertIn("-format_whitelist", window, command)
        case.assertEqual(
            window[window.index("-protocol_whitelist") + 1], "file")


class WhitelistInputTests(unittest.TestCase):
    def test_broll_base_and_assets(self):
        plan = {"slots": [
            {"start": 3, "end": 5, "asset": "a.mp4"},
            {"start": 6, "end": 8, "asset": "b.png"}]}
        assert_every_input_whitelisted(
            self, broll.build_broll_command("base.mp4", plan, "out.mp4"))

    def test_mix_video_music_and_cues(self):
        command = audio_mix.build_mix_command(
            "v.mp4", "out.mp4", music="m.mp3",
            cues=[{"at": 1.0, "kind": "pop"}], duration=10)
        assert_every_input_whitelisted(self, command)

    def test_tracking_source(self):
        path = tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=640, source_height=480)
        assert_every_input_whitelisted(
            self, tracking.build_tracked_render_command(
                "in.mp4", "out.mp4", path))

    def test_synth_lavfi_is_exempt(self):
        command = audio_mix.synth_sfx_command("pop", "pop.wav")
        self.assertIn("lavfi", command)
        self.assertNotIn("-protocol_whitelist", command)


class PowerShellQuoteTests(unittest.TestCase):
    def test_quoted_or_pathlike_first_token_gets_call_operator(self):
        self.assertTrue(voice._powershell_quote(
            ["my tool.exe", "--x"]).startswith("& 'my tool.exe'"))
        self.assertTrue(voice._powershell_quote(
            [r"C:\tools\tts.exe", "--x"]).startswith("& "))
        self.assertTrue(voice._powershell_quote(
            [".\\tts.exe"]).startswith("& "))
        self.assertTrue(voice._powershell_quote(
            ["./tts"]).startswith("& "))

    def test_bare_command_unchanged(self):
        self.assertEqual(voice._powershell_quote(["tts", "--text", "oi"]),
                         "tts --text oi")


class RetakesTests(unittest.TestCase):
    def test_overlapping_removals_merged_effective_counted(self):
        edl = {"segments": [{"start": 0, "end": 10},
                            {"start": 20, "end": 30}],
               "source_duration": 30}
        report = {"removals": [
            {"remove_start": 2, "remove_end": 5},
            {"remove_start": 4, "remove_end": 6},   # overlaps previous
            {"remove_start": 100, "remove_end": 101},  # outside: ignored
            {"remove_start": 25, "remove_end": 35}]}
        cleaned = retakes.apply_retakes_to_edl(edl, report)
        self.assertEqual(
            [(s["start"], s["end"]) for s in cleaned["segments"]],
            [(0, 2), (6, 10), (20, 25)])
        self.assertEqual(cleaned["retakes_applied"], 3)  # originals intersecting
        self.assertEqual(cleaned["retakes_ignored"], 1)

    def test_piece_cap(self):
        edl = {"segments": [{"start": i * 6, "end": i * 6 + 3}
                            for i in range(90_000)]}
        report = {"removals": [
            {"remove_start": i * 6 + 1, "remove_end": i * 6 + 2}
            for i in range(20_000)]}
        with self.assertRaisesRegex(ValueError, "pieces"):
            retakes.apply_retakes_to_edl(edl, report)


class VoiceWavTests(unittest.TestCase):
    def _wav(self, path, rate, frames_bytes, channels=1):
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(channels)
            handle.setsampwidth(2)
            handle.setframerate(rate)
            handle.writeframes(frames_bytes)

    def test_over_15_minutes_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "long.wav"
            rate = 8000
            self._wav(path, rate, b"\x00\x00" * rate * 60 * 16)
            with self.assertRaisesRegex(ValueError, "15 min"):
                voice.analyze_wav_sample(path)

    def test_block_statistics(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voz.wav"
            samples = [0, 32767, -32768, 100] * 4000
            self._wav(path, 8000, struct.pack(f"<{len(samples)}h", *samples))
            report = voice.analyze_wav_sample(path)
            self.assertEqual(report["peak"], 1.0)
            self.assertEqual(report["clipped_ratio"], 0.5)
            self.assertEqual(report["silence_ratio"], 0.5)


class VoicePlanSetupTests(unittest.TestCase):
    def test_setup_commands_both_platforms(self):
        plan = voice.provider_plan(
            "xtts", sample="voz.wav", script="Oi. Tudo bem?",
            output="saida/voice.wav")
        by_platform = plan["setup_commands_by_platform"]
        windows = "\n".join(by_platform["windows"])
        self.assertIn("New-Item -ItemType Directory -Force -Path 'work'",
                      windows)
        self.assertIn("'saida'", windows)
        self.assertIn("Set-Content -LiteralPath 'work\\voice-list.txt'",
                      windows)
        self.assertIn("ForEach-Object", windows)
        posix = "\n".join(by_platform["posix"])
        self.assertIn("mkdir -p work saida", posix)
        self.assertIn("> work/voice-list.txt", posix)
        self.assertEqual(plan["setup_commands"],
                         by_platform["windows" if os.name == "nt"
                                     else "posix"])

    @unittest.skipIf(os.name == "nt", "posix setup execution")
    def test_posix_setup_runs_from_zero(self):
        plan = voice.provider_plan(
            "xtts", sample="voz.wav", script="Oi. Tudo bem?",
            output="saida/voice.wav")
        with tempfile.TemporaryDirectory() as tmp:
            for command in plan["setup_commands_by_platform"]["posix"]:
                subprocess.run(["sh", "-c", command], cwd=tmp, check=True)
            self.assertTrue((Path(tmp) / "work").is_dir())
            self.assertTrue((Path(tmp) / "saida").is_dir())
            self.assertEqual(
                (Path(tmp) / "work" / "voice-list.txt").read_text(
                    encoding="utf-8"),
                plan["join_list_content"])


class BrollScanTests(unittest.TestCase):
    def test_symlink_asset_and_dir_skipped_sidecar_link_flagged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "catalog"
            root.mkdir()
            outside = Path(tmp) / "outside.mp4"
            outside.write_bytes(b"x")
            (root / "real.mp4").write_bytes(b"x")
            secret = Path(tmp) / "secret.json"
            secret.write_text(json.dumps({"title": "segredo"}),
                              encoding="utf-8")
            try:
                (root / "linked.mp4").symlink_to(outside)
                (root / "real.mp4.json").symlink_to(secret)
                sub = Path(tmp) / "sub"
                sub.mkdir()
                (sub / "hidden.mp4").write_bytes(b"x")
                (root / "subdir").symlink_to(sub, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("symlinks unavailable")
            catalog = broll.scan_catalog(root)
            self.assertEqual([Path(a["path"]).name for a in catalog],
                             ["real.mp4"])
            self.assertIn("sidecar_error", catalog[0])
            self.assertNotEqual(catalog[0]["title"], "segredo")

    def test_visited_and_asset_caps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(5):
                (root / f"a{i}.mp4").write_bytes(b"x")
            with mock.patch.object(broll, "MAX_SCAN_VISITED", 3):
                with self.assertRaisesRegex(ValueError, "entries visited"):
                    broll.scan_catalog(root)
            with mock.patch.object(broll, "MAX_CATALOG_ASSETS", 3):
                with self.assertRaisesRegex(ValueError, "cap 3 assets"):
                    broll.scan_catalog(root)


class BrollSlotTests(unittest.TestCase):
    def build(self, slots, **kwargs):
        return broll.build_broll_command(
            "base.mp4", {"slots": slots}, "out.mp4", **kwargs)

    def test_overlap_unsorted_and_far_future_refused(self):
        with self.assertRaisesRegex(ValueError, "non-overlapping"):
            self.build([{"start": 3, "end": 6, "asset": "a.mp4"},
                        {"start": 5, "end": 7, "asset": "b.mp4"}])
        with self.assertRaisesRegex(ValueError, "non-overlapping"):
            self.build([{"start": 6, "end": 8, "asset": "a.mp4"},
                        {"start": 3, "end": 5, "asset": "b.mp4"}])
        with self.assertRaises(ValueError):
            self.build([{"start": 8 * 24 * 3600,
                         "end": 8 * 24 * 3600 + 2, "asset": "a.mp4"}])

    def test_end_beyond_base_duration_refused_touching_ok(self):
        with self.assertRaisesRegex(ValueError, "base duration"):
            self.build([{"start": 9, "end": 11, "asset": "a.mp4"}],
                       base_duration=10)
        plan = {"duration": 10, "slots": [
            {"start": 9, "end": 10.2, "asset": "a.mp4"}]}
        with self.assertRaisesRegex(ValueError, "base duration"):
            broll.build_broll_command("base.mp4", plan, "out.mp4")
        command = self.build(
            [{"start": 3, "end": 5, "asset": "a.mp4"},
             {"start": 5, "end": 7, "asset": "b.mp4"}], base_duration=7)
        self.assertIn("-i", command)


class CinemaPlayerTests(unittest.TestCase):
    def valid(self):
        return cinema.build_plan("Oi", ["morph-blob-hero"], 3)

    def test_valid_plan_and_extra_fields_not_embedded(self):
        plan = self.valid()
        plan["evil"] = "x" * 5000
        page = cinema.html_player(plan)
        self.assertIn("PLAN=", page)
        self.assertNotIn("evil", page)

    def test_forged_scenes_refused(self):
        mutations = [
            lambda p: p.update(duration=1e308),
            lambda p: p.update(duration=99),
            lambda p: p["scenes"][0].update(duration=1e308),
            lambda p: p["scenes"][0].update(duration=0.5),
            lambda p: p["scenes"][0].update(start=-1),
            lambda p: p["scenes"][0].pop("start"),
            lambda p: p["scenes"][0].update(title=123),
            lambda p: p["scenes"][0].update(template=None),
            lambda p: p["scenes"][0].update(
                palette=["red", "#ffffff", "#000000"]),
            lambda p: p["scenes"][0].update(palette=["#ffffff"] * 2),
            lambda p: p["scenes"][0].update(palette=["#ffffff"] * 4),
        ]
        for mutate in mutations:
            plan = self.valid()
            mutate(plan)
            with self.assertRaises(ValueError, msg=str(plan)[:120]):
                cinema.html_player(plan)


class McpTests(unittest.TestCase):
    def initialize(self, params=None):
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
        if params is not None:
            request["params"] = params
        return mcp_server.handle(request)["result"]["protocolVersion"]

    def test_version_negotiation(self):
        self.assertEqual(
            self.initialize({"protocolVersion": "2025-03-26"}),
            "2025-03-26")
        self.assertEqual(
            self.initialize({"protocolVersion": "1999-01-01"}),
            mcp_server.SUPPORTED_PROTOCOL_VERSIONS[0])
        self.assertEqual(self.initialize(),
                         mcp_server.DEFAULT_PROTOCOL_VERSION)

    def test_broken_pipe_returns_zero(self):
        class BrokenStdout(io.StringIO):
            def write(self, text):
                raise BrokenPipeError("closed")

            def flush(self):
                raise BrokenPipeError("closed")

        for payload in (b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n',
                        b"not json\n"):
            stdin = io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8")
            with mock.patch.object(mcp_server.sys, "stdin", stdin), \
                    mock.patch.object(mcp_server.sys, "stdout",
                                      BrokenStdout()):
                self.assertEqual(mcp_server.serve(), 0)


class TrackingTests(unittest.TestCase):
    def test_absolute_caps(self):
        for row in ({"t": 1e9, "x": 0, "y": 0, "w": 10, "h": 10},
                    {"t": 0, "x": 0, "y": 0, "w": 1e9, "h": 10},
                    {"t": 0, "x": -1e9, "y": 0, "w": 10, "h": 10}):
            with self.assertRaises(ValueError, msg=str(row)):
                tracking.smooth_path([row])

    def test_duration_bounds_detections(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(json.dumps({
                "duration": 5,
                "detections": [{"t": 9, "x": 0, "y": 0, "w": 10, "h": 10}],
            }), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "beyond the source"):
                tracking.load_detections(path)
            path.write_text(json.dumps(
                [{"t": 9, "x": 0, "y": 0, "w": 10, "h": 10}]),
                encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "beyond the source"):
                tracking.load_detections(path, duration=5)
        with self.assertRaisesRegex(ValueError, "beyond the source"):
            tracking.crop_path(
                [{"t": 9, "x": 0, "y": 0, "w": 10, "h": 10}],
                source_width=640, source_height=480, duration=5)

    def test_rotation_swaps_dimensions(self):
        path = tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=1920, source_height=1080, rotation=90)
        self.assertEqual(path["source"], {"width": 1080, "height": 1920})
        plain = tracking.crop_path(
            [{"t": 0, "x": 10, "y": 10, "w": 50, "h": 50}],
            source_width=1920, source_height=1080)
        self.assertEqual(plain["source"], {"width": 1920, "height": 1080})
        anchor = tracking.callout_anchor(
            {"t": 0, "x": 900, "y": 10, "w": 50, "h": 50},
            source_width=1920, source_height=1080, rotation=270)
        # Rotated width 1080: face right edge 950/1080 leaves no
        # room on the right, so the anchor sits left of the face
        # (6.4.64: never clamped back onto the face).
        self.assertLess(anchor["x"], 900 / 1080)

    @unittest.skipIf(os.name == "nt", "fifo is posix-only")
    def test_fifo_detections_refused_without_blocking(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            os.mkfifo(path)
            with self.assertRaisesRegex(ValueError, "regular file"):
                tracking.load_detections(path)


class ApprovalFrameTests(unittest.TestCase):
    EDL = {"segments": [{"start": 0, "end": 2}], "source_duration": 3}

    def test_external_frames_refused(self):
        for frame in ("//evil.example/x.jpg", "https://evil.example/x.jpg",
                      "data:image/png;base64,AAAA", r"pasta\x.jpg",
                      "C:/frames/x.jpg", ""):
            with self.assertRaises(ValueError, msg=frame):
                qa.approval_sheet_html(self.EDL, [frame])

    def test_segment_quoting(self):
        page = qa.approval_sheet_html(self.EDL, ["minha pasta/a:b #1.jpg"])
        self.assertIn('src="minha%20pasta/a%3Ab%20%231.jpg"', page)


class SceneSeedTests(unittest.TestCase):
    def scene(self, seed):
        base = dict(scenes.scene_library()[0])
        base["seed"] = seed
        return base

    def test_seed_must_be_1_to_16_hex_digits(self):
        for seed in ("-1", "+abc", " abc", "a" * 17, "", 123, "xyz"):
            with self.assertRaises(ValueError, msg=repr(seed)):
                scenes.scene_preview_html(self.scene(seed))
        self.assertIn("let seed=171", scenes.scene_preview_html(
            self.scene("AB")))


class MotionCapTests(unittest.TestCase):
    def test_text_caps(self):
        with self.assertRaises(ValueError):
            motion.counter_ass("x" * 81, 10)
        with self.assertRaises(ValueError):
            motion.counter_ass("ok", 10, prefix="x" * 17)
        with self.assertRaises(ValueError):
            motion.counter_ass("ok", 10, suffix="x" * 17)
        with self.assertRaises(ValueError):
            motion.bar_chart_ass("x" * 61, [("a", 1)])
        with self.assertRaises(ValueError):
            motion.callout_ass("x" * 81)
        # At-cap values still render.
        self.assertIn("Dialogue", motion.counter_ass(
            "x" * 80, 10, prefix="R$ ", suffix="%"))
        self.assertIn("Dialogue", motion.bar_chart_ass("x" * 60, [("a", 1)]))
        self.assertIn("Dialogue", motion.callout_ass("x" * 80))


if __name__ == "__main__":
    unittest.main()
