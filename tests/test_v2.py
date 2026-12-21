import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.audio_mix import build_mix_command, cue_sheet_from_studio, synth_sfx_command
from reelforge.benchmark import benchmark_markdown, benchmark_report
from reelforge.core import Word, build_edl
from reelforge.retakes import apply_retakes_to_edl, detect_retakes
from reelforge.scenes import get_scene, library_stats, scene_library, scene_preview_html, search_scenes
from reelforge.tracking import callout_anchor, crop_expression, crop_path, smooth_path


class TrackingTests(unittest.TestCase):
    DETS = [
        {"t": 0.0, "x": 800, "y": 200, "w": 300, "h": 300},
        {"t": 0.5, "x": 900, "y": 210, "w": 300, "h": 300},
        {"t": 1.0, "x": 1200, "y": 220, "w": 300, "h": 300},
    ]

    def test_smoothing_reduces_jump(self):
        smoothed = smooth_path(self.DETS)
        self.assertLess(smoothed[1]["cx"] - smoothed[0]["cx"], 100)

    def test_crop_path_stays_in_frame(self):
        path = crop_path(self.DETS, source_width=1920, source_height=1080)
        for frame in path["keyframes"]:
            self.assertGreaterEqual(frame["x"], 0)
            self.assertLessEqual(frame["x"] + frame["w"], 1920)
        self.assertIn("crop=", crop_expression(path))
        self.assertIn("if(lt(t,", crop_expression(path))

    def test_callout_anchor_beside_face(self):
        anchor = callout_anchor(self.DETS[0], source_width=1920, source_height=1080)
        self.assertGreater(anchor["x"], 0.5)
        self.assertLessEqual(anchor["y"], 0.80)


class RetakeTests(unittest.TestCase):
    def _words(self):
        raw = [
            ("Você", 0.1), ("não", 0.5), ("assinou", 0.8), ("pela", 1.3),
            ("empresa.", 1.6),
            ("Você", 3.0), ("não", 3.4), ("assinou", 3.7), ("pela", 4.2),
            ("empresa,", 4.5), ("assinou", 5.0), ("por", 5.5), ("você.", 5.8),
        ]
        return [Word(text, start, start + 0.35) for text, start in raw]

    def test_detects_and_applies(self):
        words = self._words()
        report = detect_retakes(words)
        self.assertEqual(report["retakes_found"], 1)
        edl = build_edl(words, source="x.mp4", duration=7.0)
        cleaned = apply_retakes_to_edl(edl, report)
        self.assertLess(cleaned["edited_duration"], edl["edited_duration"])
        self.assertEqual(cleaned["retakes_applied"], 1)


class MixTests(unittest.TestCase):
    def test_ducking_graph(self):
        command = build_mix_command(
            "in.mp4", "out.mp4", music="music.mp3",
            cues=[{"at": 2.5, "kind": "whoosh"}], duration=10)
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("sidechaincompress", graph)
        self.assertIn("adelay=delays=2500:all=1", graph)
        self.assertIn("loudnorm", graph)

    def test_sfx_synth_and_cues(self):
        self.assertIn("anoisesrc", " ".join(synth_sfx_command("whoosh", "w.wav")))
        plan = {"scenes": [{"index": 0, "start": 0.0, "sfx": "whoosh + sub hit"},
                           {"index": 1, "start": 4.0, "sfx": "none"}]}
        cues = cue_sheet_from_studio(plan)
        # "whoosh + sub hit" is two cues (6.4.50), not just the first.
        self.assertEqual([c["kind"] for c in cues], ["whoosh", "hit"])


class SceneLibraryTests(unittest.TestCase):
    def test_768_unique_original_scenes(self):
        scenes = scene_library()
        self.assertEqual(len(scenes), 768)
        self.assertEqual(len({s["id"] for s in scenes}), 768)
        stats = library_stats()
        self.assertEqual(stats["categories"], 12)
        self.assertTrue(stats["original"])

    def test_search_show_preview(self):
        self.assertTrue(search_scenes("legal-authority"))
        scene = get_scene("3d-scene-loop-threejs")
        self.assertIn("Three.js", scene["prompt"])
        self.assertIn("<canvas", scene_preview_html(scene))


class BenchmarkTests(unittest.TestCase):
    def test_feature_vs_adoption_separation(self):
        report = benchmark_report()
        top = report["rows"][0]
        self.assertEqual(top["project"], "ReelForge")
        self.assertEqual(top["checklist_percent"], 100)
        self.assertEqual(top["prompt_library"], 868)
        hyper = next(r for r in report["rows"] if r["project"] == "HyperFrames")
        self.assertGreater(hyper["stars"], 100000)
        self.assertIn("does not prove", benchmark_markdown())


if __name__ == "__main__":
    unittest.main()
