import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.core import (
    Word,
    build_edl,
    group_words,
    plan_keep_segments,
    remap_words,
    slugify,
    to_ass,
    to_srt,
    words_from_data,
)
from reelforge.ffmpeg_tools import build_filter_graph, build_render_command

WORDS = [
    Word("Você", 0.10, 0.40),
    Word("assinou", 0.45, 0.90),
    Word("por", 0.95, 1.10),
    Word("você.", 1.15, 1.60),
    Word("Agora", 3.20, 3.60),
    Word("presta", 3.65, 4.00),
    Word("atenção.", 4.05, 4.70),
]


class PlanTests(unittest.TestCase):
    def test_long_pause_becomes_a_cut(self):
        segments = plan_keep_segments(WORDS, max_gap=0.45, padding=0.08, duration=6.0)
        self.assertEqual(len(segments), 2)
        self.assertAlmostEqual(segments[0].start, 0.02)
        self.assertAlmostEqual(segments[0].end, 1.68)
        self.assertAlmostEqual(segments[1].start, 3.12)

    def test_never_cuts_inside_a_word(self):
        segments = plan_keep_segments(WORDS, max_gap=0.01, padding=0.0)
        for word in WORDS:
            self.assertTrue(
                any(s.start <= word.start and word.end <= s.end for s in segments),
                word,
            )

    def test_edl_reports_removed_time(self):
        edl = build_edl(WORDS, source="input.mp4", duration=6.0)
        self.assertEqual(len(edl["segments"]), 2)
        self.assertGreater(edl["removed_duration"], 1.0)
        self.assertLess(edl["edited_duration"], edl["source_duration"])

    def test_remap_drops_cut_words_and_shifts_time(self):
        segments = plan_keep_segments(WORDS, max_gap=0.45, padding=0.08)
        remapped = remap_words(WORDS + [Word("silêncio", 2.2, 2.5)], segments)
        self.assertEqual(len(remapped), len(WORDS))
        self.assertLess(remapped[-1].end, WORDS[-1].end)


class TranscriptTests(unittest.TestCase):
    def test_faster_whisper_shape(self):
        data = {
            "segments": [
                {
                    "start": 0,
                    "end": 1,
                    "text": "olá mundo",
                    "words": [
                        {"word": "olá", "start": 0.0, "end": 0.4},
                        {"word": "mundo", "start": 0.5, "end": 1.0},
                    ],
                }
            ]
        }
        self.assertEqual([w.text for w in words_from_data(data)], ["olá", "mundo"])

    def test_segment_only_fallback(self):
        data = {"segments": [{"start": 0, "end": 2, "text": "dois tokens"}]}
        words = words_from_data(data)
        self.assertEqual(len(words), 2)
        self.assertAlmostEqual(words[1].start, 1.0)


class CaptionTests(unittest.TestCase):
    def test_grouping_respects_sentence_breaks(self):
        groups = group_words(WORDS, max_words=10, max_chars=80, max_duration=10)
        self.assertEqual(len(groups), 2)

    def test_ass_has_word_highlight_and_safe_margin(self):
        ass = to_ass(WORDS, width=1080, height=1920)
        self.assertIn("PlayResX: 1080", ass)
        self.assertIn("\\c&H0000D7FF", ass)
        self.assertIn("VOCÊ", ass)

    def test_ass_escapes_braces(self):
        ass = to_ass([Word("{perigo}", 0, 1)])
        self.assertIn("\\{PERIGO\\}", ass)

    def test_srt_timestamps(self):
        srt = to_srt(WORDS)
        self.assertIn("00:00:00,100 -->", srt)


class RenderTests(unittest.TestCase):
    def test_vertical_cover_graph(self):
        graph = build_filter_graph(preset="reels", fit="cover")
        self.assertIn("crop=1080:1920", graph)
        self.assertIn("loudnorm", graph)

    def test_blur_fit_and_progress_bar(self):
        graph = build_filter_graph(
            preset="shorts", fit="blur", progress_bar=True, edited_duration=12.0
        )
        self.assertIn("boxblur", graph)
        self.assertIn("drawbox", graph)

    def test_segment_concat_graph(self):
        segments = plan_keep_segments(WORDS, duration=6.0)
        graph = build_filter_graph(segments=segments)
        self.assertIn("concat=n=2:v=1:a=1", graph)
        self.assertIn("atrim", graph)

    def test_command_is_argument_list(self):
        command = build_render_command("in.mp4", "out.mp4")
        self.assertIn("-filter_complex", command)
        self.assertEqual(command[-1], "out.mp4")

    def test_slugify(self):
        self.assertEqual(slugify("Meu Vídeo Final!"), "meu-video-final")


if __name__ == "__main__":
    unittest.main()


class V02Tests(unittest.TestCase):
    def test_analyze(self):
        from reelforge.core import analyze_transcript

        report = analyze_transcript(WORDS + [Word("né", 5.0, 5.2)])
        self.assertGreater(report["words_per_minute"], 0)
        self.assertIn("Você", report["hook_first_3s"])
        self.assertEqual(report["filler_words"].get("né"), 1)
        self.assertLess(
            report["estimated_edited_duration"], report["duration"]
        )

    def test_title_ass_safe_zones(self):
        from reelforge.core import to_title_ass

        ass = to_title_ass("Você assinou por você", subtitle="O aval escondido",
                           brand="Roger Pimentel • Advocacia")
        self.assertIn("VOCÊ ASSINOU POR", ass)  # wrapped, never overflowing
        self.assertIn("Style: Brand", ass)

    def test_punch_in_edl_and_graph(self):
        edl = build_edl(WORDS, source="x.mp4", duration=6.0, punch_in=True)
        self.assertEqual(edl["segments"][1]["zoom"], 1.08)
        from reelforge.core import segments_from_edl

        graph = build_filter_graph(segments=segments_from_edl(edl))
        self.assertIn("scale=1166:2073", graph)  # punch-in segment framing

    def test_new_caption_styles(self):
        for style in ("neon-cyan", "minimal-mono", "karaoke-box"):
            self.assertIn("Dialogue:", to_ass(WORDS, style=style))

    def test_prompt_bank(self):
        from reelforge.prompts import PROMPTS, get_prompt, search_prompts

        self.assertGreaterEqual(len(PROMPTS), 30)
        self.assertIn("reels", get_prompt("primeira-edicao")["prompt"])
        self.assertTrue(search_prompts("advogado") or search_prompts("jurídico"))
