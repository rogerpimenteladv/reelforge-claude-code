import json
import math
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.broll import build_broll_command, match_assets, plan_broll, scan_catalog
from reelforge.core import Word
from reelforge.motion import (
    bar_chart_ass,
    callout_ass,
    counter_ass,
    kinetic_typography_ass,
    lower_third_ass,
    progress_ring_ass,
)
from reelforge.studio import studio_plan
from reelforge.three_d import blender_script, shot_list, three_scene_html
from reelforge.voice import (
    analyze_wav_sample,
    consent_manifest,
    provider_plan,
    segment_script,
)

WORDS = [
    Word("Você", 0.1, 0.4), Word("perdeu", 0.45, 0.8), Word("R$ 50 mil", 0.85, 1.4),
    Word("nesse", 1.45, 1.7), Word("golpe.", 1.75, 2.1),
    Word("O", 3.0, 3.1), Word("banco", 3.15, 3.5), Word("não", 3.55, 3.8),
    Word("avisou", 3.85, 4.2), Word("nada.", 4.25, 4.6),
    Word("Manda", 8.0, 8.3), Word("para", 8.35, 8.55), Word("seu", 8.6, 8.8),
    Word("sócio.", 8.85, 9.2),
]


class MotionTests(unittest.TestCase):
    def test_lower_third_moves_and_names(self):
        ass = lower_third_ass("Roger Pimentel", "Advocacia empresarial")
        self.assertIn("\\move(", ass)
        self.assertIn("ROGER PIMENTEL", ass)

    def test_counter_counts_up(self):
        ass = counter_ass("prejuízo", 50000, prefix="R$ ")
        self.assertIn("R$ 50.000", ass)
        self.assertIn("PREJUÍZO", ass)

    def test_chart_clips_bars(self):
        ass = bar_chart_ass("Custos", [("Juros", 80), ("Taxas", 20)])
        self.assertIn("\\clip(", ass)
        self.assertIn("Juros", ass)

    def test_callout_and_progress(self):
        self.assertIn("ATENÇÃO", callout_ass("atenção"))
        self.assertEqual(progress_ring_ass(duration=12).count("Dialogue:"), 12)

    def test_kinetic_styles_and_emphasis(self):
        for style in ("impact", "cascade", "orbit", "minimal"):
            ass = kinetic_typography_ass(WORDS, style=style)
            self.assertIn("GOLPE.", ass)
        with self.assertRaises(ValueError):
            kinetic_typography_ass(WORDS, style="nope")


class BrollTests(unittest.TestCase):
    def _catalog(self, root: Path):
        (root / "banco-fachada.mp4").write_bytes(b"x")
        (root / "banco-fachada.mp4.json").write_text(json.dumps({
            "title": "Fachada de banco", "tags": ["banco", "dinheiro"],
            "license": "CC0", "source": "local"}), encoding="utf-8")
        (root / "contrato-mesa.png").write_bytes(b"x")
        return scan_catalog(root)

    def test_scan_match_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            catalog = self._catalog(Path(tmp))
            self.assertEqual(len(catalog), 2)
            matches = match_assets("o banco não avisou nada", catalog)
            self.assertTrue(matches and matches[0]["license"] == "CC0")
            plan = plan_broll(WORDS, catalog, every_seconds=3)
            self.assertTrue(plan["slots"])
            self.assertTrue(all(s["start"] >= 3 for s in plan["slots"]))

    def test_broll_command_modes(self):
        plan = {"mode": "pip", "slots": [
            {"start": 3, "end": 5, "asset": "a.mp4", "mode": "pip"},
            {"start": 6, "end": 8, "asset": "b.png", "mode": "fullscreen"}]}
        command = build_broll_command("base.mp4", plan, "out.mp4")
        graph = command[command.index("-filter_complex") + 1]
        self.assertIn("overlay", graph)
        self.assertIn("gte(t,3.000)*lt(t,5.000)", graph)
        self.assertIn("-loop", command)


class VoiceTests(unittest.TestCase):
    def test_consent_required_fields(self):
        manifest = consent_manifest(speaker="Roger", owner="Roger",
                                    purpose="conteúdo", sample="voz.wav")
        self.assertIn("disclosure_text", manifest)
        with self.assertRaises(ValueError):
            consent_manifest(speaker="", owner="x", purpose="y", sample="z")

    def test_wav_qa(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "voz.wav"
            rate = 22050
            frames = b"".join(
                struct.pack("<h", int(
                    12000 * (0.25 + 0.75 * abs(math.sin(
                        2 * math.pi * 2 * i / rate)))
                    * math.sin(2 * math.pi * 180 * i / rate)
                    * (1 if (i // (rate // 2)) % 2 == 0 else 0.15)))
                for i in range(rate * 8))
            with wave.open(str(path), "wb") as handle:
                handle.setnchannels(1); handle.setsampwidth(2)
                handle.setframerate(rate); handle.writeframes(frames)
            report = analyze_wav_sample(path)
            self.assertTrue(report["ready"], report)
            self.assertAlmostEqual(report["duration"], 8.0, places=1)

    def test_provider_plans(self):
        for provider in ("xtts", "f5", "openvoice", "elevenlabs"):
            plan = provider_plan(provider, sample="voz.wav",
                                 script="Primeira frase. Segunda frase aqui.")
            self.assertTrue(plan["requires_consent_manifest"])
            self.assertTrue(plan["chunks"])
        self.assertIn("api", provider_plan("elevenlabs", sample="v.wav", script="Oi."))
        self.assertEqual(len(segment_script("Um. Dois. Três.", max_chars=8)), 3)


class ThreeDTests(unittest.TestCase):
    def test_three_scene(self):
        html = three_scene_html("ROGER PIMENTEL", "Advocacia")
        self.assertIn("three.module.js", html)
        self.assertIn("TorusKnotGeometry", html)

    def test_blender_script_photoreal_tier(self):
        script = blender_script("Produto", model_path="assets/p.glb",
                                hdri_path="assets/studio.exr")
        self.assertIn("CYCLES", script)
        self.assertIn("import_scene.gltf", script)
        self.assertIn("ShaderNodeTexEnvironment", script)

    def test_shot_list_states_requirements(self):
        plan = shot_list("Hero")
        self.assertEqual(len(plan["shots"]), 3)
        self.assertTrue(any("HDRI" in r for r in plan["photoreal_requirements"]))


class StudioTests(unittest.TestCase):
    def test_studio_plan_jobs(self):
        plan = studio_plan(WORDS, title="Golpe")
        jobs = [s["job"] for s in plan["scenes"]]
        self.assertEqual(jobs[0], "hook")
        self.assertIn("qa_checklist", plan)
        self.assertIn("broll", plan["layers"])

    def test_prompt_bank_is_100(self):
        from reelforge.prompts import PROMPTS

        self.assertEqual(len(PROMPTS), 100)
        self.assertEqual(len({p["id"] for p in PROMPTS}), 100)
        categories = {p["category"] for p in PROMPTS}
        for expected in ("Voz clonada", "Motion graphics", "B-roll",
                         "Kinetic typography", "3D e CGI"):
            self.assertIn(expected, categories)


if __name__ == "__main__":
    unittest.main()
