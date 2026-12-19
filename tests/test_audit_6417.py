"""Guards for the v6.4.17 five-front audit findings."""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from reelforge import cli, mcp_server, qa, voice  # noqa: E402
from reelforge.audio_mix import build_mix_command  # noqa: E402
from reelforge.broll import build_broll_command  # noqa: E402
from reelforge.core import Segment, Word, load_words, plan_keep_segments, segments_from_edl, slugify  # noqa: E402
from reelforge.ffmpeg_tools import build_filter_graph, build_render_command  # noqa: E402
from reelforge.motion import kinetic_typography_ass  # noqa: E402
from reelforge.tracking import crop_expression, crop_path  # noqa: E402


class CodeAudit6417(unittest.TestCase):
    def test_mix_without_music_has_no_unconnected_key(self):
        cmd = build_mix_command("v.mp4", "o.mp4")
        graph = cmd[cmd.index("-filter_complex") + 1]
        self.assertNotIn("asplit", graph)
        cmd = build_mix_command("v.mp4", "o.mp4", music="m.mp3")
        self.assertIn("sidechaincompress", cmd[cmd.index("-filter_complex") + 1])

    def test_mix_silent_base_is_duration_bounded(self):
        cmd = build_mix_command("v.mp4", "o.mp4", music="m.mp3",
                                has_audio=False, duration=2.0)
        self.assertIn("-t", cmd)
        cmd = build_mix_command("v.mp4", "o.mp4", music="m.mp3", has_audio=False)
        self.assertIn("-shortest", cmd)

    def test_mix_cue_validation(self):
        with self.assertRaises(ValueError):
            build_mix_command("v.mp4", "o.mp4",
                              cues=[{"at": -1, "kind": "pop"}])
        with self.assertRaises(ValueError):
            build_mix_command("v.mp4", "o.mp4",
                              cues=[{"at": 0, "kind": "pop", "gain": float("nan")}])

    def test_empty_edl_refused(self):
        with self.assertRaises(ValueError):
            segments_from_edl({"segments": []})
        with self.assertRaises(ValueError):
            build_filter_graph(segments=[])

    def test_blur_with_segments(self):
        graph = build_filter_graph(fit="blur", segments=[Segment(0, 1), Segment(2, 3)])
        self.assertIn("boxblur", graph)

    def test_segment_validation(self):
        for bad in [(0, 1, float("inf")), (float("nan"), 1, 1), (2, 1, 1), (-1, 1, 1)]:
            with self.assertRaises(ValueError):
                Segment(*bad)

    def test_plan_beyond_duration_never_invents_time(self):
        with self.assertRaises(ValueError):
            plan_keep_segments([Word("oi", 10, 11)], duration=5)
        segs = plan_keep_segments([Word("oi", 1, 2), Word("tarde", 10, 11)],
                                  duration=5)
        self.assertTrue(all(s.end <= 5 for s in segs))

    def test_bom_json_loads(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.json"
            path.write_bytes(b'\xef\xbb\xbf{"words":[{"word":"oi","start":0,"end":1}]}')
            self.assertEqual(load_words(path)[0].text, "oi")

    def test_dash_output_is_safe(self):
        self.assertEqual(build_render_command("v.mp4", "-dash.mp4")[-1], "./-dash.mp4")
        self.assertEqual(build_mix_command("v.mp4", "-o.mp4")[-1], "./-o.mp4")
        self.assertEqual(build_broll_command("b.mp4", {"slots": [{"start": 0, "end": 2, "asset": "a.mp4"}]}, "-o.mp4")[-1], "./-o.mp4")

    def test_powershell_quoting_neutralizes_subexpression(self):
        import os
        old = os.name
        try:
            cli.os.name = "nt"  # type: ignore[misc]
            quoted = cli._quote_cmd(["tts", "--text", "$(calc) $HOME 'x'"])
        finally:
            cli.os.name = old  # type: ignore[misc]
        self.assertIn("'$(calc) $HOME ''x'''", quoted)
        self.assertNotIn('"$(calc)', quoted)

    def test_voice_hard_split_and_join_list(self):
        chunks = voice.segment_script("palavra " * 300)
        self.assertTrue(all(c["chars"] <= 240 for c in chunks))
        plan = voice.provider_plan("xtts", sample="v.wav", script="Oi. Tudo bem?")
        self.assertIn("file 'voice-000.wav'", plan["join_list_content"])
        with self.assertRaises(ValueError):
            voice.segment_script("   ")

    def test_qa_without_input_is_not_ready(self):
        self.assertEqual(qa.self_check()["verdict"], "review")

    def test_mcp_nonstring_method(self):
        resp = mcp_server.handle({"method": 123, "id": 1})
        self.assertIn("error", resp)

    def test_tracking_crop_min_and_expression_cap(self):
        dets = [{"t": i * 0.5, "x": 500, "y": 0, "w": 10, "h": 1} for i in range(300)]
        path = crop_path(dets, source_width=1000, source_height=2)
        self.assertGreaterEqual(path["crop"]["width"], 2)
        self.assertGreaterEqual(path["crop"]["height"], 2)
        self.assertLess(len(crop_expression(path)), 20000)

    def test_slugify_ptbr_and_broll_base_normalized(self):
        self.assertEqual(slugify("Vídeo Ação Jurídica"), "video-acao-juridica")
        cmd = build_broll_command("b.mp4", {"slots": [{"start": 0, "end": 2, "asset": "a.mp4"}]}, "o.mp4", preset="reels")
        self.assertIn("scale=1080:1920", cmd[cmd.index("-filter_complex") + 1])


class SurfaceAudit6417(unittest.TestCase):
    def test_installers_and_namespace(self):
        ps1 = (ROOT / "install.ps1").read_text(encoding='utf-8')
        self.assertIn('if (-not $userPath) { $userPath = "" }', ps1)
        self.assertIn("[transcribe]", ps1)
        sh = (ROOT / "install.sh").read_text(encoding='utf-8')
        self.assertIn("command -v reelforge", sh)
        self.assertIn("[transcribe]", sh)
        for name in ["README.md", "docs/FLOW.md", "docs/index.html"]:
            text = (ROOT / name).read_text(encoding='utf-8')
            self.assertNotIn("run `/doctor`", text, name)
            self.assertIn("/reelforge-claude-code:doctor", text, name)

    def test_readme_absolute_links_for_pypi(self):
        text = (ROOT / "README.md").read_text(encoding='utf-8')
        self.assertNotIn('src="assets/', text)
        self.assertEqual(re.findall(r"\]\((?!https?://|#)[^)]+\)", text), [])

    def test_dashboard_claims(self):
        dash = (ROOT / "docs/index.html").read_text(encoding='utf-8')
        self.assertNotIn("868 prompts/cenas jogáveis", dash)
        self.assertNotIn("mono:1", dash)
        self.assertIn("768 prompts de cena + 100 briefs", dash)
        self.assertNotIn("768 cenas jogáveis", dash)


if __name__ == "__main__":
    unittest.main()
