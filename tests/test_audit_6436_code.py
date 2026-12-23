"""Audit v6.4.36 (code front) regression guards.

Pins: mix voice padded to the known picture duration before
amix/sidechain (music/SFX no longer cut when the voice ends early),
batch passing edited_duration like render, render with unknown
duration passing None (specific --progress-bar error), b-roll split
resizing the base into the lower half during the slot (mixed modes
included), voice setup deleting stale work/voice-*.wav chunks with
per-chunk destinations for openvoice/elevenlabs, seo_pack sorting
words chronologically, one-line motion fields collapsing whitespace,
and kinetic typography materializing via _collect_words.
"""
import argparse
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import (  # noqa: E402
    audio_mix, broll, cli, distribute, motion, voice)
from reelforge.core import Word  # noqa: E402


def _graph(command):
    return " ".join(str(part) for part in command)


class MixVoicePadTests(unittest.TestCase):
    def test_voice_padded_before_amix_and_sidechain(self):
        graph = _graph(audio_mix.build_mix_command(
            "v.mp4", "o.mp4", music="m.mp3", duration=30.0))
        self.assertIn(
            "[0:a:0]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:30.000,"
            "asetpts=PTS-STARTPTS,asplit=2[voice][key]", graph)
        self.assertLess(graph.index("apad"), graph.index("amix="))
        self.assertIn("amix=inputs=2:duration=first", graph)

    def test_voice_padded_with_cues_only(self):
        graph = _graph(audio_mix.build_mix_command(
            "v.mp4", "o.mp4",
            cues=[{"at": 25.0, "kind": "pop"}], duration=30.0))
        self.assertIn("apad,atrim=0:30.000", graph)
        self.assertLess(graph.index("apad"), graph.index("amix="))

    def test_unknown_duration_keeps_voice_defined_mix(self):
        graph = _graph(audio_mix.build_mix_command(
            "v.mp4", "o.mp4", music="m.mp3"))
        self.assertIn("[0:a:0]aresample=48000,aformat=channel_layouts=stereo,asplit=2[voice][key]", graph)
        self.assertNotIn("apad", graph)


class BatchRenderDurationTests(unittest.TestCase):
    def _batch(self, info):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "in"
            source.mkdir()
            (source / "a.mp4").touch()
            args = argparse.Namespace(
                input_dir=str(source), output_dir=str(Path(tmp) / "out"),
                preset="reels", fit="cover", dry_run=True)
            with mock.patch.object(cli, "probe", return_value=info), \
                    mock.patch.object(
                        cli, "build_render_command",
                        return_value=["ffmpeg"]) as build, \
                    redirect_stdout(io.StringIO()):
                self.assertEqual(cli.cmd_batch(args), 0)
            return build.call_args.kwargs

    def test_batch_passes_known_edited_duration(self):
        kwargs = self._batch({
            "has_video": True, "width": 1080, "has_audio": True,
            "video_duration": 12.5, "duration": 12.5})
        self.assertEqual(kwargs["edited_duration"], 12.5)

    def test_batch_unknown_duration_is_none(self):
        kwargs = self._batch({
            "has_video": True, "width": 1080, "has_audio": True,
            "video_duration": 0, "duration": 0})
        self.assertIsNone(kwargs["edited_duration"])

    def _render_args(self, progress_bar):
        return argparse.Namespace(
            source="in.mp4", output="out.mp4", edl=None, captions=None,
            title_file=None, overlay_ass=[], style=None, grade="none",
            preset="reels", fit="cover", fps=30,
            progress_bar=progress_bar, dry_run=True,
            no_loudnorm=False, crf=18)

    def test_render_unknown_duration_passes_none(self):
        info = {"has_video": True, "width": 1080, "has_audio": True,
                "video_duration": 0, "duration": 0}
        with mock.patch.object(cli, "probe", return_value=info), \
                redirect_stdout(io.StringIO()):
            self.assertEqual(cli.cmd_render(self._render_args(False)), 0)

    def test_render_progress_bar_without_duration_specific_error(self):
        info = {"has_video": True, "width": 1080, "has_audio": True,
                "video_duration": 0, "duration": 0}
        with mock.patch.object(cli, "probe", return_value=info):
            with self.assertRaises(ValueError) as caught:
                cli.cmd_render(self._render_args(True))
        self.assertIn("--progress-bar needs a known video duration",
                      str(caught.exception))


class BrollSplitTests(unittest.TestCase):
    def test_split_resizes_base_into_lower_half(self):
        graph = _graph(broll.build_broll_command(
            "base.mp4",
            {"slots": [{"start": 2, "end": 5, "asset": "a.mp4",
                        "mode": "split"}]},
            "o.mp4", preset="reels"))
        self.assertIn("[base]split=2[full1][src1]", graph)
        self.assertIn("[src1]scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,setsar=1[bottom1]", graph)
        self.assertIn(
            "[full1][bottom1]overlay=x=0:y=960:"
            "enable='gte(t,2.000)*lt(t,5.000)':eof_action=pass[comp1]",
            graph)
        self.assertIn("[comp1][b1]overlay=x=0:y=0:", graph)

    def test_split_inside_mixed_modes(self):
        graph = _graph(broll.build_broll_command(
            "base.mp4",
            {"slots": [
                {"start": 0, "end": 2, "asset": "a.mp4", "mode": "pip"},
                {"start": 2, "end": 5, "asset": "b.mp4", "mode": "split"},
                {"start": 5, "end": 7, "asset": "c.mp4",
                 "mode": "fullscreen"},
            ]},
            "o.mp4", preset="reels"))
        # Split branch comes from the running composite ([v1]), and
        # the fullscreen slot then overlays the split composite.
        self.assertIn("[v1]split=2[full2][src2]", graph)
        self.assertIn("[comp2][b2]overlay=x=0:y=0:", graph)
        self.assertIn("enable='gte(t,2.000)*lt(t,5.000)'", graph)
        self.assertIn("[v2][b3]overlay=x=0:y=0:", graph)


class VoiceStaleChunkTests(unittest.TestCase):
    def test_setup_deletes_stale_chunks_both_platforms(self):
        plan = voice.provider_plan(
            "xtts", sample="voz.wav", script="A" * 200 + ". " + "B" * 200 + ".",
            output="saida/voice.wav")
        windows = "\n".join(plan["setup_commands_by_platform"]["windows"])
        posix = "\n".join(plan["setup_commands_by_platform"]["posix"])
        self.assertIn("Get-ChildItem -LiteralPath 'work' "
                      "-Filter 'voice-*.wav' -File | Remove-Item -Force",
                      windows)
        self.assertIn(
            "find work -maxdepth 1 -type f -name 'voice-*.wav' -delete",
            posix)
        self.assertIn("deletes stale work/voice-*.wav",
                      plan["setup_note"])
        self.assertEqual(plan["chunk_outputs"],
                         ["work/voice-000.wav", "work/voice-001.wav"])

    @unittest.skipIf(os.name == "nt", "posix setup execution")
    def test_posix_setup_removes_old_chunks_keeps_rest(self):
        plan = voice.provider_plan(
            "xtts", sample="voz.wav", script="Oi.",
            output="saida/voice.wav")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            work.mkdir()
            (work / "voice-000.wav").write_bytes(b"old")
            (work / "voice-999.wav").write_bytes(b"older")
            (work / "keep.txt").write_text("x", encoding="utf-8")
            for command in plan["setup_commands_by_platform"]["posix"]:
                subprocess.run(["sh", "-c", command], cwd=tmp, check=True)
            self.assertFalse((work / "voice-000.wav").exists())
            self.assertFalse((work / "voice-999.wav").exists())
            self.assertTrue((work / "keep.txt").exists())
            self.assertEqual(
                (work / "voice-list.txt").read_text(encoding="utf-8"),
                plan["join_list_content"])

    def test_openvoice_chunk_destinations(self):
        plan = voice.provider_plan(
            "openvoice", sample="voz.wav", script="A" * 200 + ". " + "B" * 200 + ".",
            output="saida/voice.wav")
        joined = "\n".join(plan["commands"])
        self.assertIn("save the converted audio as work/voice-000.wav",
                      joined)
        self.assertIn("save the converted audio as work/voice-001.wav",
                      joined)

    def test_elevenlabs_chunk_destinations_beside_payloads(self):
        plan = voice.provider_plan(
            "elevenlabs", sample="voz.wav", script="A" * 200 + ". " + "B" * 200 + ".",
            output="saida/voice.wav")
        self.assertEqual(plan["api"]["chunk_outputs"],
                         plan["chunk_outputs"])
        self.assertEqual(len(plan["api"]["payloads"]),
                         len(plan["chunk_outputs"]))
        for payload in plan["api"]["payloads"]:
            self.assertNotIn("output_file", payload)
        self.assertIn("chunk_outputs[i]", plan["api"]["save_note"])

    def test_sample_or_output_under_stale_pattern_refused(self):
        with self.assertRaises(ValueError) as caught:
            voice.provider_plan(
                "xtts", sample="work/voice-ref.wav", script="Oi.",
                output="saida/voice.wav")
        self.assertIn("deletes as stale chunks", str(caught.exception))
        with self.assertRaises(ValueError) as caught:
            voice.provider_plan(
                "xtts", sample="voz.wav", script="Oi.",
                output="work/voice-999.wav")
        self.assertIn("deletes as stale chunks", str(caught.exception))


class SeoOrderTests(unittest.TestCase):
    def test_words_sorted_by_start_then_end(self):
        words = [Word(f"palavra{i}", float(i), float(i) + 0.5)
                 for i in range(12)]
        pack = distribute.seo_pack(list(reversed(words)))
        self.assertEqual(
            pack["hook_first_line"],
            " ".join(f"palavra{i}" for i in range(9)))


class MotionOneLineTests(unittest.TestCase):
    def test_lower_third_name_role_collapsed(self):
        content = motion.lower_third_ass(
            "Roger\n  Pimentel", "Advogado\tTributário")
        self.assertIn("ROGER PIMENTEL", content)
        self.assertIn("Advogado Tributário", content)
        self.assertNotIn("\\N", content)

    def test_counter_fields_collapsed_keeping_affix_space(self):
        content = motion.counter_ass(
            "faturamento\nanual", 1000, prefix="R$\n", suffix="\nmil")
        self.assertIn("R$ 1.000 mil", content)
        self.assertIn("FATURAMENTO ANUAL", content)
        self.assertNotIn("\\N", content)

    def test_chart_labels_collapsed(self):
        content = motion.bar_chart_ass(
            "Vendas", [("Janeiro\n2026", 10), ("Fevereiro\t2026", 5)])
        self.assertIn("Janeiro 2026", content)
        self.assertIn("Fevereiro 2026", content)
        self.assertNotIn("\\N", content)


class KineticCollectWordsTests(unittest.TestCase):
    def test_non_word_items_named_type_error(self):
        with self.assertRaises(TypeError) as caught:
            motion.kinetic_typography_ass(["oi"])
        self.assertIn("words[0] must be a Word", str(caught.exception))
        with self.assertRaises(TypeError):
            motion.kinetic_typography_ass(None)
        with self.assertRaises(TypeError):
            motion.kinetic_typography_ass("oi")

    def test_generator_of_words_accepted(self):
        content = motion.kinetic_typography_ass(
            iter([Word("oi", 0.0, 0.5), Word("mundo", 0.5, 1.0)]))
        self.assertIn("OI", content)
        self.assertIn("MUNDO", content)


if __name__ == "__main__":
    unittest.main()
