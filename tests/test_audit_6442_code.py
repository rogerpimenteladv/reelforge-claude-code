"""Audit 6.4.42 code guards: invisible text, canvas floors,
multi-line geometry, counter steps, atomic-write targets,
transcript whitespace, timeline export quantization, voice
surrogates/language/UTF-16, SFX token cues, merged counters,
self-check caps."""
import os
import tempfile
import unittest
from pathlib import Path

from reelforge import audio_mix, cinema, distribute, motion, qa, three_d, voice
from reelforge.core import (Segment, Word, atomic_write_text,
                            plan_keep_segments, strip_c0, to_ass,
                            to_title_ass, words_from_data)
from reelforge.retakes import apply_retakes_to_edl

INVISIBLE = ["\u2066", "\u2069", "\u206a", "\u061c", "\u00ad",
             "\u034f", "\u115f", "\u17b4", "\u180e", "\u2800",
             "\u3164", "\uffa0", "\ufe0f", "\u0301",
             "\U000e0001", "\U000e0041"]


class InvisibleTextTest(unittest.TestCase):
    def test_strip_c0_covers_format_bidi_tag(self):
        for char in INVISIBLE:
            if char in ("\u0301", "\ufe0f"):
                # combining mark / variation selector next to a
                # visible base: preserved since 6.4.48 (composed
                # emoji); standalone still strips and refuses.
                continue
            self.assertEqual(strip_c0(f"a{char}b"), "ab", repr(char))

    def test_invisible_only_titles_refused(self):
        for char in INVISIBLE:
            for build in (
                    lambda: cinema.build_plan(char),
                    lambda: distribute.cover_ass(char),
                    lambda: motion.lower_third_ass(char),
                    lambda: motion.counter_ass(char, 1),
                    lambda: motion.bar_chart_ass(char, [("a", 1)]),
                    lambda: motion.bar_chart_ass("T", [(char, 1)]),
                    lambda: motion.callout_ass(char),
                    lambda: to_title_ass(char),
                    lambda: three_d.three_scene_html(char),
                    lambda: three_d.blender_script(char)):
                with self.assertRaises(ValueError, msg=repr(char)):
                    build()

    def test_bidi_isolates_stripped_from_text(self):
        ass = motion.lower_third_ass("preco \u2066evil\u2069 fim")
        self.assertNotIn("\u2066", ass)
        self.assertNotIn("\u2069", ass)


class CanvasFloorTest(unittest.TestCase):
    def test_small_canvases_refused_by_name(self):
        word = [Word("hello", 0, 1)]
        for build in (
                lambda: motion.bar_chart_ass(
                    "T", [("a", 1)], width=16, height=16),
                lambda: motion.kinetic_typography_ass(
                    word, width=16, height=16, style="cascade"),
                lambda: motion.progress_ring_ass(
                    duration=3, width=16, height=16),
                lambda: distribute.cover_ass(
                    "HELLO WORLD", "sub", width=16, height=1920),
                lambda: to_ass(word, width=16, height=16),
                lambda: to_title_ass("HELLO", width=16, height=1920)):
            with self.assertRaises(ValueError):
                build()


class GeometryTest(unittest.TestCase):
    def test_lower_third_multiline_refused(self):
        with self.assertRaises(ValueError):
            motion.lower_third_ass("W" * 60, "Cargo importante aqui",
                                   width=320, height=240)

    def test_bar_label_multiline_refused(self):
        with self.assertRaises(ValueError):
            motion.bar_chart_ass(
                "T", [("palavra " * 10, 10), ("b", 5)],
                width=320, height=1920)

    def test_counter_short_duration_no_stacked_steps(self):
        ass = motion.counter_ass("total", 100, duration=0.03)
        starts = [line.split(",")[1] for line in ass.splitlines()
                  if line.startswith("Dialogue: 4,") and "TOTAL" not in line]
        self.assertEqual(len(starts), len(set(starts)))


class AtomicWriteTest(unittest.TestCase):
    def test_fifo_and_symlink_targets_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "real.txt"
            target.write_text("old", encoding="utf-8")
            link = Path(tmp) / "link.txt"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("symlinks unavailable")
            with self.assertRaises(ValueError):
                atomic_write_text("new", link)
            self.assertTrue(link.is_symlink())
            if hasattr(os, "mkfifo"):
                fifo = Path(tmp) / "fifo"
                os.mkfifo(fifo)
                with self.assertRaises(ValueError):
                    atomic_write_text("new", fifo)
                self.assertTrue(fifo.exists())


class TranscriptWhitespaceTest(unittest.TestCase):
    def test_whitespace_segment_not_silently_dropped(self):
        data = {"segments": [
            {"start": 0, "end": 1, "text": "hello world"},
            {"start": 2, "end": 3, "text": "   "}]}
        with self.assertRaises(ValueError):
            words_from_data(data)

    def test_whitespace_word_falls_back_to_text(self):
        words = words_from_data(
            [{"word": " ", "text": "hello", "start": 0, "end": 1}])
        self.assertEqual([w.text for w in words], ["hello"])


class ExportTest(unittest.TestCase):
    def _edl(self, segments, source="a.mp4"):
        return {"source": source, "segments": segments}

    def test_fcpxml_frame_quantized_consistent(self):
        # Sub-frame segments are refused, not expanded to a frame.
        with self.assertRaises(ValueError):
            qa.export_fcpxml(self._edl([
                {"start": 0, "end": 0.00151},
                {"start": 0.00151, "end": 0.00302}]))
        xml = qa.export_fcpxml(self._edl([
            {"start": 0, "end": 1}, {"start": 2, "end": 3}]))
        self.assertIn('duration="60/30s"', xml)  # sequence = clips

    def test_cmx_refuses_24h(self):
        edl = self._edl([{"start": 90000, "end": 90001}])
        with self.assertRaises(ValueError):
            qa.export_cmx3600(edl)

    def test_surrogate_source_named_error(self):
        edl = self._edl([{"start": 0, "end": 1}],
                        source="a\ud800.mp4")
        with self.assertRaises(ValueError):
            qa.export_cmx3600(edl)
        with self.assertRaises(ValueError):
            qa.export_fcpxml(edl)


class VoiceTest(unittest.TestCase):
    def test_segment_script_surrogate_refused(self):
        with self.assertRaises(ValueError):
            voice.segment_script("\ud800 hello world")

    def test_dubbing_language_validated(self):
        with self.assertRaises(ValueError):
            voice.dubbing_plan("ola mundo", target_language="pt\nX")
        plan = voice.dubbing_plan("ola mundo", target_language="pt-BR")
        self.assertEqual(plan["target_language"], "pt-BR")

    def test_command_length_utf16(self):
        sample = "😀" * 16500 + ".wav"
        with self.assertRaises(ValueError):
            voice.provider_plan("f5", sample=sample,
                                script="ola mundo")


class AudioMixTest(unittest.TestCase):
    def test_cue_whole_token_match(self):
        plan = {"scenes": [{"index": 0, "start": 0,
                            "sfx": "popular music, sticky note"}]}
        self.assertEqual(audio_mix.cue_sheet_from_studio(plan), [])
        plan["scenes"][0]["sfx"] = "pop + tick"
        cues = audio_mix.cue_sheet_from_studio(plan)
        self.assertEqual(cues[0]["kind"], "pop")

    def test_delay_rounds_not_truncates(self):
        cmd = audio_mix.build_mix_command(
            "v.mp4", "o.mp4",
            cues=[{"kind": "pop", "at": 1.9999}])
        self.assertIn("adelay=delays=2000:all=1", " ".join(cmd))


class CountersTest(unittest.TestCase):
    def test_retakes_applied_counts_merged(self):
        edl = {"source": "a.mp4", "source_duration": 10,
               "segments": [{"start": 0, "end": 10}]}
        report = {"removals": [
            {"remove_start": 2, "remove_end": 3},
            {"remove_start": 2, "remove_end": 3},
            {"remove_start": 2.5, "remove_end": 4}]}
        result = apply_retakes_to_edl(edl, report)
        self.assertEqual(result["retakes_applied"], 3)  # originals, merged cut

    def test_plan_merge_rounds(self):
        words = [Word("a", 0.0, 1.0), Word("b", 1.1, 2.343456)]
        segments = plan_keep_segments(words, padding=0.08)
        for segment in segments:
            self.assertAlmostEqual(
                segment.end - segment.start, segment.duration,
                places=3)


class SelfCheckCapsTest(unittest.TestCase):
    def test_filler_and_hook_caps(self):
        with self.assertRaises(ValueError):
            qa.self_check(analysis={
                "hook_first_3s": "x" * 10001,
                "words_per_minute": 150, "filler_words": {}})
        with self.assertRaises(ValueError):
            qa.self_check(analysis={
                "hook_first_3s": "oi", "words_per_minute": 150,
                "filler_words": {str(i): 0 for i in range(10001)}})


if __name__ == "__main__":
    unittest.main()
