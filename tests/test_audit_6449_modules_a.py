"""Guards for audit round 6.4.49 (modules A: broll/tracking/
three_d/studio/voice/audio_mix)."""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import audio_mix, broll, studio, three_d, tracking, voice


class BrollJunctionTests(unittest.TestCase):  # 5
    def test_reparse_attribute_detected(self):
        class Entry:
            def stat(self, follow_symlinks=False):
                return types.SimpleNamespace(st_file_attributes=0x400)
        self.assertTrue(broll._is_reparse_point("x", Entry()))

        class Plain:
            def stat(self, follow_symlinks=False):
                return types.SimpleNamespace(st_file_attributes=0x10)
        self.assertFalse(broll._is_reparse_point("x", Plain()))

    def test_junction_subfolder_not_descended(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inside.mp4").write_bytes(b"x")
            escape = root / "escape"
            escape.mkdir()
            (escape / "outside.mp4").write_bytes(b"x")
            real = broll._is_reparse_point
            with mock.patch.object(
                    broll, "_is_reparse_point",
                    side_effect=lambda p, e=None:
                        Path(p).name == "escape" or real(p, e)):
                catalog = broll.scan_catalog(root)
            self.assertEqual([Path(a["path"]).name for a in catalog],
                             ["inside.mp4"])

    def test_symlinked_subfolder_still_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            outside = Path(tmp) / "outside"
            root.mkdir()
            outside.mkdir()
            (outside / "secret.mp4").write_bytes(b"x")
            (root / "ok.mp4").write_bytes(b"x")
            try:
                (root / "link").symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("symlinks unavailable")
            catalog = broll.scan_catalog(root)
            self.assertEqual([Path(a["path"]).name for a in catalog],
                             ["ok.mp4"])


class TrackingIncrementalTests(unittest.TestCase):  # 7
    def _load(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(text, encoding="utf-8")
            return tracking.load_detections(path)

    def test_cap_aborts_during_read_not_after_loads(self):
        row = '{"t":0,"x":0,"y":0,"w":10,"h":10}'
        text = "[" + ",".join([row] * 200_001) + "GARBAGE-NOT-JSON"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text(text, encoding="utf-8")
            with mock.patch.object(
                    tracking.json, "loads",
                    side_effect=AssertionError("json.loads used")):
                with self.assertRaisesRegex(ValueError, "too many"):
                    tracking.load_detections(path)

    def test_accepted_formats_unchanged(self):
        row = '{"t":1,"x":0,"y":0,"w":10,"h":10}'
        self.assertEqual(len(self._load(f"[{row}]")), 1)
        self.assertEqual(
            len(self._load(f'{{"duration":5,"detections":[{row}]}}')), 1)
        self.assertEqual(
            len(self._load(f'{{"detections":[{row}],"duration":5}}')), 1)
        self.assertEqual(
            len(self._load(
                '{"meta":{"note":"} ] \\" tricky","n":[1,{"a":2}]},'
                f'"detections":[{row}],"source_duration":9}}')), 1)
        with self.assertRaisesRegex(ValueError, "beyond"):
            self._load(f'{{"detections":[{row}],"duration":0.5}}')

    def test_invalid_still_refused(self):
        for text in ("", "5", "{}", "[]",
                     '[{"t":0,"x":0,"y":0,"w":10,"h":10},]',
                     '[{"t":0,"x":0,"y":0,"w":10,"h":10}] extra',
                     '{"detections":5}'):
            with self.assertRaises(ValueError, msg=text):
                self._load(text)


class TrackingDeadbandTests(unittest.TestCase):  # 18
    def test_sustained_offset_moves_crop(self):
        dets = [{"t": 0, "x": 0, "y": 0, "w": 10, "h": 10}] + [
            {"t": i, "x": 17, "y": 0, "w": 10, "h": 10}
            for i in range(1, 30)]
        smoothed = tracking.smooth_path(dets)
        self.assertGreater(smoothed[-1]["cx"], smoothed[0]["cx"] + 10)

    def test_slow_drift_not_frozen(self):
        dets = [{"t": i * 0.1, "x": i * 2, "y": 0, "w": 10, "h": 10}
                for i in range(60)]
        smoothed = tracking.smooth_path(dets)
        self.assertGreater(smoothed[-1]["cx"], 100)

    def test_sub_deadband_jitter_stays_put(self):
        dets = [{"t": i, "x": (2 if i % 2 else -2), "y": 0,
                 "w": 10, "h": 10} for i in range(20)]
        smoothed = tracking.smooth_path(dets)
        self.assertTrue(all(s["cx"] == smoothed[0]["cx"]
                            for s in smoothed))


class _Euler:
    def __init__(self):
        self.x = self.y = self.z = 0.0


class _FakeObj:
    def __init__(self, name, data=None):
        self.name = name
        self.data = data if data is not None else types.SimpleNamespace(
            materials=[])
        self.parent = None
        self.location = (0, 0, 0)
        self.rotation_euler = _Euler()
        self.matrix_parent_inverse = None
        self.empty_display_type = None
        self.keyframes = []
        self.matrix_world = types.SimpleNamespace(
            inverted=lambda: "identity-inverse")

    def keyframe_insert(self, prop, frame=None):
        self.keyframes.append((prop, frame))


class BlenderEmptyTests(unittest.TestCase):  # 19
    def test_all_imported_roots_parented_to_animated_empty(self):
        script = three_d.blender_script("Hero", model_path="model.glb")
        created = []

        def make_obj(name, data=None):
            obj = _FakeObj(name, data)
            created.append(obj)
            return obj

        def node_tree(names):
            nodes = {}
            for name in names:
                nodes[name] = types.SimpleNamespace(
                    inputs={k: types.SimpleNamespace(default_value=None)
                            for k in ("Base Color", "Metallic",
                                      "Roughness", "Color")})
                nodes[name].inputs[1] = types.SimpleNamespace(
                    default_value=None)
            return types.SimpleNamespace(
                nodes=nodes,
                links=types.SimpleNamespace(
                    new=lambda *a: None))

        scene = types.SimpleNamespace(
            render=types.SimpleNamespace(
                image_settings=types.SimpleNamespace()),
            cycles=types.SimpleNamespace(),
            view_settings=types.SimpleNamespace(),
            collection=types.SimpleNamespace(
                objects=types.SimpleNamespace(link=lambda o: None)),
            frame_set=lambda f: None)
        context = types.SimpleNamespace(
            scene=scene, selected_objects=[], object=None)

        def import_gltf(filepath):
            body = make_obj("Body")
            head = make_obj("Head")
            arm = make_obj("Arm")
            arm.parent = body
            context.selected_objects = [body, head, arm]

        def primitive(name):
            def add(**kwargs):
                context.object = make_obj(name)
            return add

        bpy = types.ModuleType("bpy")
        bpy.context = context
        bpy.data = types.SimpleNamespace(
            worlds=types.SimpleNamespace(new=lambda n: types.SimpleNamespace(
                node_tree=node_tree(["Background"]))),
            materials=types.SimpleNamespace(
                new=lambda n: types.SimpleNamespace(
                    node_tree=node_tree(["Principled BSDF"]))),
            objects=types.SimpleNamespace(new=make_obj),
            lights=types.SimpleNamespace(
                new=lambda n, k: types.SimpleNamespace()),
            cameras=types.SimpleNamespace(
                new=lambda n: types.SimpleNamespace()),
            images=types.SimpleNamespace(load=lambda p: None))
        bpy.ops = types.SimpleNamespace(
            wm=types.SimpleNamespace(
                read_factory_settings=lambda **k: None),
            import_scene=types.SimpleNamespace(gltf=import_gltf),
            mesh=types.SimpleNamespace(
                primitive_torus_knot_add=primitive("Torus"),
                primitive_cylinder_add=primitive("Cylinder"),
                primitive_plane_add=primitive("Plane")),
            render=types.SimpleNamespace(render=lambda **k: None))
        mathutils = types.ModuleType("mathutils")

        class Vector(tuple):
            def __sub__(self, other):
                return Vector(a - b for a, b in zip(self, other))

            def to_track_quat(self, *args):
                return types.SimpleNamespace(
                    to_euler=lambda: _Euler())
        mathutils.Vector = Vector
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                with mock.patch.dict(sys.modules,
                                     {"bpy": bpy,
                                      "mathutils": mathutils}):
                    exec(compile(script, "blender_scene.py", "exec"),
                         {"__name__": "__main__"})
            finally:
                os.chdir(cwd)
        by_name = {o.name: o for o in created}
        hero = by_name["ReelForgeHero"]
        self.assertIs(by_name["Body"].parent, hero)
        self.assertIs(by_name["Head"].parent, hero)
        self.assertIs(by_name["Arm"].parent, by_name["Body"])
        self.assertEqual(
            [f for prop, f in hero.keyframes
             if prop == "rotation_euler"], [1, 180])
        self.assertEqual(by_name["Body"].keyframes, [])
        self.assertEqual(by_name["Head"].keyframes, [])


class StudioCounterTests(unittest.TestCase):  # 20 + 36
    def _number(self, text):
        match = studio.NUMBER_RE.search(text)
        return match.group(0).strip() if match else None

    def test_long_units_and_singulars(self):
        self.assertEqual(self._number("5 milhões de reais"), "5 milhões")
        self.assertEqual(self._number("1 milhão"), "1 milhão")
        self.assertEqual(self._number("5 mil pessoas"), "5 mil")
        self.assertEqual(self._number("1 dia"), "1 dia")
        self.assertEqual(self._number("2 dias"), "2 dias")
        self.assertEqual(self._number("1 ano"), "1 ano")
        self.assertEqual(self._number("1 vez"), "1 vez")
        self.assertEqual(self._number("3 vezes"), "3 vezes")

    def test_sign_kept(self):
        self.assertEqual(self._number("caiu -5% hoje"), "-5%")
        self.assertEqual(self._number("R$ -5 mil"), "R$ -5 mil")

    def test_unit_boundary(self):
        self.assertNotEqual(self._number("5 milímetros"), "5 mil")
        self.assertNotEqual(self._number("5 diaspora"), "5 dias")

    def test_jobs_plural_and_conjugated(self):
        cases = {
            "os riscos aumentaram": "risk",
            "multas pesadas": "risk",
            "bloqueios na conta": "risk",
            "provas fortes 10%": "proof-number",
            "resultados reais 10%": "proof-number",
            "compartilhem isso": "cta",
            "salvam esse vídeo": "cta",
            "seguem o perfil": "cta",
            "comentem aqui": "cta",
        }
        for text, job in cases.items():
            self.assertEqual(studio._phrase_job(text, 1, 10.0)["job"],
                             job, text)

    def test_stemming_no_prefix_false_positives(self):
        for text in ("provavelmente sim", "o salvador chegou",
                     "mandato novo"):
            self.assertEqual(studio._phrase_job(text, 1, 10.0)["job"],
                             "explain", text)


class VoiceTests(unittest.TestCase):  # 23 + 24
    def _plan(self, output):
        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                return voice.provider_plan(
                    "xtts", sample="ref.wav", script="Olá mundo.",
                    output=output)
            finally:
                os.chdir(cwd)

    def test_output_must_be_local_path(self):
        for bad in ("https://evil.example/voice.wav",
                    r"\\server\share\voice.wav", "voice%03d.wav"):
            with self.assertRaises(ValueError, msg=bad):
                self._plan(bad)

    def test_setup_dirs_per_platform(self):
        plan = self._plan(r"a\b\voice.wav")
        windows = plan["setup_commands_by_platform"]["windows"]
        posix = plan["setup_commands_by_platform"]["posix"]
        self.assertTrue(any(r"'a\b'" in cmd for cmd in windows))
        # POSIX: backslash is a filename char, output dir is "."
        self.assertIn("[ -L work ]", posix[0])  # anti-symlink guard first
        # 6.4.53: one chained command per platform.
        self.assertEqual(len(posix), 1)
        self.assertIn("; mkdir -p work;", posix[0])
        plan = self._plan("a/b/voice.wav")
        self.assertIn("; mkdir -p work a/b;",
                      plan["setup_commands_by_platform"]["posix"][0])

    def test_hard_split_grapheme_boundaries(self):
        cases = [("e\u0301" * 30, 10), ("👨‍👩‍👧‍👦" * 10, 10),
                 ("🇧🇷" * 10, 10), ("✈️" * 20, 7), ("👍🏽" * 10, 5)]
        for text, max_chars in cases:
            # A spoken word anchors the chunk: emoji/mark-only
            # chunks are dropped as invisible TTS payload (6.4.50).
            text = "fala " + text
            chunks = voice.segment_script(text, max_chars=max_chars)
            self.assertEqual(
                "".join(c["text"] for c in chunks).replace(" ", ""),
                text.replace(" ", ""))
            for chunk in chunks:
                piece = chunk["text"]
                # No chunk starts with a combining mark / VS /
                # modifier / ZWJ, and none ends mid-ZWJ-sequence.
                self.assertFalse(voice._is_grapheme_extend(piece[0]),
                                 repr(piece))
                self.assertFalse(piece.endswith("\u200d"), repr(piece))


class AudioMixTests(unittest.TestCase):  # 25
    def test_forged_falsy_cue_path_refused(self):
        for bad in (False, 0, [], ""):
            with self.assertRaises(ValueError, msg=repr(bad)):
                audio_mix.build_mix_command(
                    "v.mp4", "o.mp4",
                    cues=[{"at": 1, "kind": "pop", "path": bad}])
        # Absent/None path still means "use the kind file".
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4",
            cues=[{"at": 1, "kind": "pop", "path": None}])
        self.assertIn("assets/sfx/pop.wav", command)

    def test_cue_after_voice_without_duration_not_cut(self):
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", cues=[{"at": 25, "kind": "pop"}])
        self.assertTrue(any("duration=longest" in part
                            for part in command))

    def test_cue_with_looped_music_requires_duration(self):
        with self.assertRaisesRegex(ValueError, "duration"):
            audio_mix.build_mix_command(
                "v.mp4", "o.mp4", music="m.mp3",
                cues=[{"at": 25, "kind": "pop"}])
        command = audio_mix.build_mix_command(
            "v.mp4", "o.mp4", music="m.mp3",
            cues=[{"at": 25, "kind": "pop"}], duration=30)
        self.assertTrue(any("duration=first" in part
                            for part in command))


class BrollSidecarSplitTests(unittest.TestCase):  # 28
    def test_sidecar_error_truncated_to_validator_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            (root / "clip.mp4.json").write_text("{}", encoding="utf-8")
            with mock.patch.object(broll.json, "loads",
                                   side_effect=ValueError("x" * 9000)):
                catalog = broll.scan_catalog(root)
            self.assertLessEqual(len(catalog[0]["sidecar_error"]), 8192)
            # Round-trip: plan/match must accept what scan emitted.
            broll._validate_catalog_asset(catalog[0])

    def test_split_lower_half_scale_crop(self):
        command = broll.build_broll_command(
            "base.mp4",
            {"slots": [{"start": 2, "end": 5, "asset": "a.mp4",
                        "mode": "split"}]},
            "o.mp4", preset="reels")
        graph = " ".join(str(part) for part in command)
        self.assertIn(
            "[src1]scale=1080:960:force_original_aspect_ratio=increase,"
            "crop=1080:960,setsar=1[bottom1]", graph)


class ThreeHudTests(unittest.TestCase):  # 37
    def test_hud_clamped_and_lcg_imul(self):
        html = three_d.three_scene_html("Título " * 20, "Sub " * 20)
        self.assertIn("clamp(28px,9vw,64px)", html)
        self.assertIn("clamp(16px,4vw,26px)", html)
        self.assertIn("max-height:42vh", html)
        self.assertIn("-webkit-line-clamp:3", html)
        self.assertIn("Math.imul(_seed, 1664525)", html)
        self.assertNotIn("Math.random", html)


if __name__ == "__main__":
    unittest.main()
