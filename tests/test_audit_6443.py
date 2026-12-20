"""v6.4.43 audit guards: dry-run outputs, doctor encoders, forged
segments, caption clamps, C1/invisible text, geometry floors,
broll/tracking/retakes/mix, voice/QA/MCP, plugin/installers."""
import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path

from reelforge import (audio_mix, broll, cinema, core, distribute, motion,
                       mcp_server, qa, retakes, scenes, studio, styles,
                       three_d, tracking, voice)
from reelforge.core import Segment, Word

ROOT = Path(__file__).resolve().parent.parent


class CoreCli(unittest.TestCase):
    def test_forged_segment_revalidated(self):
        seg = Segment(0, 5)
        object.__setattr__(seg, "start", float("nan"))
        with self.assertRaises(ValueError):
            core.remap_time(1.0, [seg])
        with self.assertRaises(ValueError):
            core.remap_words([Word("a", 0, 1)], [seg])
        seg2 = Segment(0, 5)
        object.__setattr__(seg2, "start", "0")
        with self.assertRaises(ValueError):
            core.remap_time(1.0, [seg2])

    def test_srt_clamp_and_ass_same_start(self):
        srt = core.to_srt([Word("a", 0, 5), Word("b", 1, 2)])
        self.assertIn("00:00:00,000 --> 00:00:01,000", srt)
        ass = core.to_ass([Word("a", 1, 1), Word("b", 1, 1)])
        self.assertEqual(ass.count("Dialogue:"), 1)

    def test_font_visible(self):
        for bad in (" ", "...", "-"):
            with self.assertRaises(ValueError):
                core.to_ass([Word("a", 0, 1)], font=bad)

    def test_c1_stripped(self):
        self.assertEqual(core.strip_c0("A\x9b31mB\u2028C\u202eD"),
                         "A31mBCD")
        self.assertNotIn("\x9b", motion.lower_third_ass("A\x9bB"))
        hook = distribute.seo_pack(
            [Word("oi\x9b\u200b mundo teste agora", 0, 1)])["hook_first_line"]
        self.assertNotIn("\x9b", hook)
        self.assertNotIn("\u200b", hook)

    def test_doctor_encoders(self):
        cli = (ROOT / "src/reelforge/cli.py").read_text(encoding="utf-8")
        for enc in ('"png"', '"mjpeg"', '"pcm_s16le"'):
            self.assertIn(enc, cli)
        # dry-run JSON outputs check possibility
        self.assertGreaterEqual(cli.count("_check_output_possible"), 10)


class Geometry(unittest.TestCase):
    def test_counter_and_cover_floor(self):
        with self.assertRaises(ValueError):
            motion.counter_ass("label", 1e15, prefix="W" * 16,
                               suffix="W" * 16, decimals=4,
                               width=480, height=320)
        with self.assertRaises(ValueError):
            distribute.cover_ass("W" * 14, "x" * 34,
                                 width=320, height=480)

    def test_callout_units_and_block(self):
        out = motion.callout_ass("W" * 80, width=320, height=240)
        self.assertNotIn("W" * 28, out)
        out = motion.callout_ass(" ".join(["palavra"] * 9),
                                 width=1080, height=240, y=100 / 240)
        self.assertIn("pos(", out)

    def test_kinetic_line_cap(self):
        with self.assertRaises(ValueError):
            motion.kinetic_typography_ass(
                [Word("x" * 200, 0, 1)], width=320, height=240)

    def test_bar_last_row_and_animation(self):
        with self.assertRaises(ValueError):
            motion.bar_chart_ass("T", [("a", 1), ("W" * 80, 1e15)],
                                 width=480, height=480)
        out = motion.bar_chart_ass(
            "T", [(f"i{i}", i + 1) for i in range(10)],
            duration=0.1, width=1080, height=1920)
        self.assertNotIn("1980", out)


class SurfacesCode(unittest.TestCase):
    def test_scene_preview_visible(self):
        with self.assertRaises(ValueError):
            scenes.scene_preview_html(
                {"title": "\u202e\x9b", "palette": "\n", "camera": "",
                 "seed": "a", "duration": 1})

    def test_surrogates_and_caps(self):
        with self.assertRaises(ValueError):
            studio.studio_plan([Word("oi", 0, 1)], title="x\ud800")
        with self.assertRaises(ValueError):
            three_d.blender_script("T", model_path="\ud800x.glb")
        with self.assertRaises(ValueError):
            distribute.seo_pack([Word("oi mundo", 0, 1)],
                                niche="x" * 2000)
        from reelforge import prompts
        with self.assertRaises(ValueError):
            prompts.list_prompts("x" * 2000)
        with self.assertRaises(ValueError) as ctx:
            styles.get_style("x" * 200000)
        self.assertLess(len(str(ctx.exception)), 500)

    def test_html_titles_stripped(self):
        plan = cinema.build_plan("A\u202eB\x9bC", ["brick-build"])
        self.assertNotIn("\u202e", plan["title"])
        self.assertNotIn("\x9b", cinema.html_player(plan))
        self.assertNotIn("\x9b", three_d.three_scene_html("A\x9bB"))


class Media(unittest.TestCase):
    def test_retarget_and_atomic_mode(self):
        from reelforge import ffmpeg_tools
        cmd = ffmpeg_tools._retarget_output(
            ["ffmpeg", "-y", "dir//out.mp4"], Path("dir/out.mp4"),
            Path("tmp.mp4"))
        self.assertEqual(cmd[-1], "tmp.mp4")
        src = (ROOT / "src/reelforge/ffmpeg_tools.py").read_text(
            encoding="utf-8")
        self.assertIn("& 0o777)", src)
        self.assertNotIn("& 0o7777", src)

    def test_tracking_preset_source_smooth(self):
        path = tracking.crop_path(
            [{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}],
            source_width=1080, source_height=1080, preset="square")
        with self.assertRaises(ValueError):
            tracking.build_tracked_render_command(
                "in.mp4", "out.mp4", path, preset="reels")
        forged = {"crop": {"width": 100, "height": 100},
                  "keyframes": [{"t": 0, "x": 16000, "y": 0,
                                 "w": 10, "h": 10}]}
        with self.assertRaises(ValueError):
            tracking.crop_expression(forged)
        forged["source"] = {"width": 1e308, "height": 100}
        with self.assertRaises(ValueError):
            tracking.crop_expression(forged)
        smoothed = tracking.smooth_path([
            {"t": 5, "x": 0, "y": 0, "w": 10, "h": 10},
            {"t": 1, "x": 0, "y": 0, "w": 10, "h": 10}])
        self.assertEqual([s["t"] for s in smoothed], [1, 5])

    def test_broll_tokens_slot_cap_adjacent(self):
        self.assertIn("北京", broll._tokens("北京 城市 夜景"))
        self.assertIn("ia", broll._tokens("IA juridica"))
        with self.assertRaises(ValueError):
            broll.plan_broll([Word("oi", 0, 1)], [],
                             every_seconds=5, slot_duration=0.1)
        plan = {"slots": [{"start": 3, "end": 5, "asset": "a.mp4"},
                          {"start": 5, "end": 7, "asset": "b.mp4"}]
                + [{"start": 10 + i, "end": 11 + i, "asset": None}
                   for i in range(200)]}
        cmd = broll.build_broll_command("base.mp4", plan, "out.mp4")
        graph = " ".join(cmd)
        self.assertIn("gte(t,3.000)*lt(t,5.000)", graph)
        self.assertNotIn("between(t,", graph)

    def test_retakes_and_mix(self):
        edl = {"segments": [{"start": 0, "end": 10}]}
        report = {"removals": [{"remove_start": 2, "remove_end": 4},
                               {"remove_start": 3, "remove_end": 5}]}
        out = retakes.apply_retakes_to_edl(edl, report)
        self.assertEqual(out["retakes_applied"], 2)
        self.assertEqual(out["retakes_ignored"], 0)
        with self.assertRaises(ValueError):
            retakes.apply_retakes_to_edl(
                {"segments": [{"start": 0, "end": 10}],
                 "source_duration": 1e308}, {"removals": []})
        plan = {"scenes": [{"start": i, "index": i, "sfx": "pop"}
                           for i in range(600)]}
        with self.assertRaises(ValueError):
            audio_mix.cue_sheet_from_studio(plan)


class VoiceQaMcp(unittest.TestCase):
    def test_voice_visible_and_consent(self):
        with self.assertRaises(ValueError):
            voice.segment_script("\u200b\u200b")
        with self.assertRaises(ValueError):
            voice.segment_script("\u0301\u0301")
        with self.assertRaises(ValueError):
            voice.consent_manifest(speaker="\u0301", owner="o",
                                   purpose="p", sample="s.wav")
        with self.assertRaises(ValueError):
            voice.consent_manifest(speaker="s", owner="o",
                                   purpose="p", sample="x" * 100000)

    def test_voice_dash_injection_and_types(self):
        plan = voice.provider_plan("xtts", sample="-evil.wav",
                                   script="-h")
        joined = " ".join(plan["commands"])
        self.assertIn("./-evil.wav", joined)
        self.assertIn("--text=-h", joined)
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                voice.provider_plan("xtts", sample="s.wav",
                                    script="oi", output=tmp + "/x.wav"
                                    if False else tmp)
        with self.assertRaises(ValueError):
            voice.dump_plan({"x": "\ud800"}, "out.json")

    def test_tone_not_ready(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tone.wav"
            with wave.open(str(path), "wb") as handle:
                handle.setnchannels(1)
                handle.setsampwidth(2)
                handle.setframerate(16000)
                frames = b"".join(
                    struct.pack("<h", int(12000 * math.sin(
                        2 * math.pi * 440 * i / 16000)))
                    for i in range(16000 * 10))
                handle.writeframes(frames)
            result = voice.analyze_wav_sample(path)
            self.assertFalse(result["ready"])
            self.assertTrue(any("tone" in i for i in result["issues"]))

    def test_qa(self):
        result = qa.self_check(analysis={
            "hook_first_3s": "\u200b\u202e", "words_per_minute": 150})
        hook_check = [c for c in result["checks"]
                      if c["check"] == "hook in first 3s"][0]
        self.assertFalse(hook_check["pass"])
        with self.assertRaises(ValueError):
            qa.export_cmx3600({"segments": [
                {"start": 86399.0, "end": 86399.999}]})
        with self.assertRaises(ValueError):
            qa.export_fcpxml({"segments": [
                {"start": 10.031, "end": 10.039}],
                "source_duration": 10.039})
        xml = qa.export_fcpxml({"segments": [
            {"start": 10, "end": 11}], "source_duration": 11})
        self.assertIn('duration="330/30s"', xml)
        with self.assertRaises(ValueError):
            qa.approval_sheet_html(
                {"segments": [{"start": 0, "end": 1}]}, ["x" * 100000])

    def test_mcp_batch_params_echo(self):
        batch = mcp_server.handle([
            {"jsonrpc": "2.0", "id": 1, "method": "ping"},
            {"jsonrpc": "2.0", "id": 2, "method": "ping"}])
        self.assertEqual([r["id"] for r in batch], [1, 2])
        for method, params in (("tools/list", "lixo"),
                               ("ping", [1, 2]),
                               ("initialize", {"capabilities": "x"})):
            resp = mcp_server.handle({"jsonrpc": "2.0", "id": 1,
                                      "method": method,
                                      "params": params})
            self.assertEqual(resp["error"]["code"], -32602, method)
        with self.assertRaises(ValueError):
            mcp_server.call_tool("reelforge_stats", {1: "a", "x": "b"})


class Plugin(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text(encoding="utf-8")

    def test_setup_conda(self):
        setup = self.read("scripts/windows/Setup-ReelForge.ps1")
        self.assertIn('Join-Path $venvHome "conda-meta"', setup)
        self.assertNotIn("Split-Path -Parent $venvHome", setup)
        self.assertIn("Get-VenvCondaBase $RepoRoot", setup)
        self.assertIn("$condaOk", setup)

    def test_doctor_tracking_voice_agent(self):
        doctor = self.read(".claude/commands/doctor.md")
        self.assertNotIn("installs/selects Python 3.12/3.11 first",
                         doctor)
        tracking_cmd = self.read(".claude/commands/tracking.md")
        self.assertIn("import cv2", tracking_cmd)
        agent = self.read(".claude/agents/voice-clone.md")
        self.assertIn("voice consent", agent)
        self.assertIn("permission prompt", agent)

    def test_install_sh_environ_and_smoke_hardlink(self):
        install = self.read("install.sh")
        self.assertNotIn('awk -v line=', install)
        self.assertIn('ENVIRON["RF_LINE"]', install)
        mac = self.read("scripts/macos/render-example.sh")
        self.assertIn("Hardlink", mac)
        win = self.read("scripts/windows/Render-Example.ps1")
        self.assertIn("Hardlink", win)
        self.assertIn("for ($hop", win)


if __name__ == "__main__":
    unittest.main()
