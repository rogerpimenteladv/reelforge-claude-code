"""Audit loop 6.4.62 guards: CI ubuntu/3.14 deep-JSON sidecar,
MTL norm/spaces, FBX whole-file scan, voice hardlink, hook ReDoS,
installer redaction/env breadth, QA section parse + ready honesty,
studio 1-scene CTA, export zoom/source, ecosystem clone dest,
retakes extras, motion edges, prompts category, scene seed,
binary pinned comment."""
import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class DeepJsonSidecarTests(unittest.TestCase):
    def test_deep_sidecar_is_sidecar_error(self):
        from reelforge import broll
        deep = '{"a":' * 20000 + "1" + "}" * 20000
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "clip.mp4").write_bytes(b"x")
            (root / "clip.mp4.json").write_text(deep, encoding="utf-8")
            self.assertIn("sidecar_error", broll.scan_catalog(root)[0])


class ThreeDTests(unittest.TestCase):
    def _model(self, td, name, body, extra=None):
        p = pathlib.Path(td) / name
        p.write_text(body, encoding="utf-8")
        for rel, content in (extra or {}).items():
            (pathlib.Path(td) / rel).write_text(content,
                                                encoding="utf-8")
        return str(p)

    def test_mtl_norm_traversal_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._model(
                td, "m.obj", "mtllib evil.mtl\n",
                {"evil.mtl": "norm -bm 1.0 ../../secret.png\n"})
            with self.assertRaises(ValueError):
                blender_script("T", model_path=model)

    def test_mtl_filename_with_spaces_traversal_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._model(
                td, "m.obj", "mtllib evil.mtl\n",
                {"evil.mtl": "map_Kd ../../secret tex.png\n"})
            with self.assertRaises(ValueError):
                blender_script("T", model_path=model)

    def test_mtl_option_form_still_ok(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            model = self._model(
                td, "m.obj", "mtllib ok.mtl\n",
                {"ok.mtl": "map_Kd -s 1 1 1 -o 0 0 0 tex.png\n",
                 "tex.png": "x"})
            self.assertIn("blender",
                          blender_script("T", model_path=model).lower())

    def test_fbx_path_past_16mb_refused(self):
        from reelforge.three_d import blender_script
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "m.fbx"
            p.write_bytes(b"\x00" * 16_000_100
                          + b"C:\\Users\\victim\\secret-texture.png")
            with self.assertRaises(ValueError):
                blender_script("T", model_path=str(p))


class VoiceHardlinkTests(unittest.TestCase):
    def test_hardlinked_output_refused(self):
        from reelforge import voice
        with tempfile.TemporaryDirectory() as tmp:
            sample = pathlib.Path(tmp) / "sample.wav"
            sample.write_bytes(b"RIFF")
            victim = pathlib.Path(tmp) / "victim.txt"
            victim.write_text("secret", encoding="utf-8")
            out = pathlib.Path(tmp) / "voice.wav"
            try:
                os.link(victim, out)
            except OSError:
                self.skipTest("hardlinks unavailable")
            with self.assertRaisesRegex(ValueError, "hardlink"):
                voice.provider_plan("xtts", sample=str(sample),
                                    script="Oi.", output=str(out))

    def test_setup_checks_hardlink_both_platforms(self):
        src = read("src/reelforge/voice.py")
        self.assertIn("-links +1", src)
        self.assertIn("HardLink", src)


class HookRedosTests(unittest.TestCase):
    def test_dangling_options_do_not_hang(self):
        import importlib.util
        import io
        import json as _json
        from contextlib import redirect_stdout
        spec = importlib.util.spec_from_file_location(
            "qa_reminder", ROOT / "hooks" / "qa_reminder.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        payload = _json.dumps({"tool_input": {
            "command": "sudo " + "-u " * 200 + "reelforge render x"}})
        start = time.monotonic()
        with redirect_stdout(io.StringIO()):
            mod.main.__globals__["sys"].stdin = io.TextIOWrapper(io.BytesIO(payload.encode()))
            try:
                mod.main()
            except SystemExit:
                pass
        self.assertLess(time.monotonic() - start, 5)


class InstallerTests(unittest.TestCase):
    def test_new_env_vars_everywhere(self):
        for rel in ("install.sh", "install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1",
                    ".claude/commands/doctor.md"):
            text = read(rel)
            for var in ("PIP_USE_PEP517", "FFREPORT"):
                self.assertIn(var, text, (rel, var))
        self.assertIn("CURL_HOME", read("install.sh"))
        self.assertIn("CURL_HOME", read(".claude/commands/doctor.md"))
        self.assertIn("FFREPORT",
                      read("scripts/macos/render-example.sh"))
        self.assertIn("FFREPORT",
                      read("scripts/windows/Render-Example.ps1"))

    def test_doctor_brew_warn_only_complete(self):
        text = read(".claude/commands/doctor.md")
        self.assertIn("HOMEBREW_ARTIFACT_DOMAIN", text)
        self.assertIn("HOMEBREW_PIP_INDEX_URL", text)

    def test_documented_invocations_hardened(self):
        for rel in ("README.md", "README.pt-BR.md",
                    "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md",
                    ".claude/commands/doctor.md",
                    "scripts/windows/Setup-ReelForge.ps1"):
            self.assertNotIn("powershell -ExecutionPolicy",
                             read(rel), rel)
        self.assertIn("env -u BASH_ENV -u ENV bash", read("README.md"))
        self.assertIn("env -u BASH_ENV -u ENV -u PS4 -u SHELLOPTS sh",
                      read(".claude/commands/doctor.md"))

    @unittest.skipUnless(shutil.which("sh"), "no sh")
    def test_sh_redaction_breadth(self):
        text = read("install.sh")
        cmd = re.search(
            r"printf '%s' \"\$pip_val\" \| (tr '[^']*' ' ' \| "
            r"tr -d '[^']*' \| tr \"'\" '\"' \| sed '[^']*' \| "
            r"sed '[^']*' \| sed '[^']*')", text).group(1)
        inp = ("access_token=AAA111 refresh_token: BBB222 "
               "'password': 'CCC333' passwd=DDD444 pwd=EEE555 "
               "apiKey=FFF666 aws_secret_access_key=GGG777 "
               "Cookie: sessionid=HHH888 response=\"III999\" "
               "private_key=JJJ000 auth=KKK111 credential=LLL222 "
               "https://idx.example/abc123zzval/simple/")
        out = subprocess.run(["sh", "-c", cmd], input=inp,
                             capture_output=True, text=True).stdout
        for secret in ("AAA111", "BBB222", "CCC333", "DDD444",
                       "EEE555", "FFF666", "GGG777", "HHH888",
                       "III999", "JJJ000", "KKK111", "LLL222",
                       "abc123zzval"):
            self.assertNotIn(secret, out)

    def test_sed_chains_bsd_sized(self):
        # BSD sed (macOS) rejected the combined 3754-char chain
        # (CI #110): each stage stays under 2500 chars.
        for chain in re.findall(r"sed '([^']{200,})'",
                                read("install.sh")):
            self.assertLess(len(chain), 2500)

    def test_ps_redaction_breadth(self):
        for rel in ("install.ps1",
                    "scripts/windows/Setup-ReelForge.ps1"):
            text = read(rel)
            self.assertIn("passwd", text, rel)
            self.assertIn("session(?:id)?", text, rel)
            self.assertIn(r"[\w-]*?(?:token|password|passwd|secret)",
                          text, rel)


class QaTests(unittest.TestCase):
    def test_forged_playres_before_section_ignored(self):
        from reelforge.qa import self_check
        ass = ("PlayResX: 16\n[Script Info]\nPlayResX: 1080\n"
               "[V4+ Styles]\nStyle: X,Arial,10,x\n")
        report = self_check(captions_ass=ass)
        check = [c for c in report["checks"]
                 if c["check"] == "caption size legible"][0]
        self.assertFalse(check["pass"])

    def test_duplicate_playres_forged(self):
        from reelforge.qa import self_check
        ass = ("[Script Info]\nPlayResX: 1080\nPlayResX: 16\n"
               "[V4+ Styles]\nStyle: X,Arial,64,x\n")
        report = self_check(captions_ass=ass)
        check = [c for c in report["checks"]
                 if c["check"] == "caption size legible"][0]
        self.assertFalse(check["pass"])

    def test_ready_needs_captions_and_studio(self):
        from reelforge.qa import self_check
        edl = {"source": "take.mp4", "source_duration": 10.0,
               "segments": [{"index": 0, "start": 0.0, "end": 3.0}]}
        report = self_check(
            edl=edl,
            analysis={"hook_first_3s": "Oi.", "words_per_minute": 160,
                      "filler_words": {}})
        self.assertEqual(report["verdict"], "review")
        joined = " ".join(report["warnings"])
        self.assertIn("captions", joined)
        self.assertIn("studio", joined)

    def test_export_zoom_carried(self):
        from reelforge.qa import export_cmx3600, export_fcpxml
        edl = {"source": "take.mp4", "source_duration": 10.0,
               "segments": [{"index": 0, "start": 0.0, "end": 3.0,
                             "zoom": 1.5}]}
        self.assertIn("ZOOM", export_cmx3600(edl))
        self.assertIn("adjust-transform", export_fcpxml(edl))

    def test_export_source_directory_refused(self):
        from reelforge.qa import export_fcpxml
        for source in ("..", ".", "folder/", "a/b.mp4/"):
            edl = {"source": source, "source_duration": 10.0,
                   "segments": [{"index": 0, "start": 0.0, "end": 3.0}]}
            with self.assertRaises(ValueError, msg=source):
                export_fcpxml(edl)


class StudioEcosystemTests(unittest.TestCase):
    def test_single_scene_plan_has_cta(self):
        from reelforge.core import Word
        from reelforge.studio import studio_plan
        plan = studio_plan([Word("Oi.", 0.0, 0.5)])
        self.assertTrue(any(s["job"] == "cta"
                            for s in plan["scenes"]))

    def test_clone_destination_outside_repo(self):
        from reelforge.ecosystem import catalog
        for row in catalog():
            self.assertIn("../reelforge-companions/", row["install"])
            self.assertIn("../reelforge-companions/",
                          row["install_windows"])
            for cmd in row["install_commands"]:
                self.assertNotIn("git -C " + row["repo"].split("/")[1]
                                 + " ", cmd)


class RetakesMotionTests(unittest.TestCase):
    def test_retakes_known_field_types(self):
        from reelforge.retakes import apply_retakes_to_edl
        edl = {"source": "take.mp4", "title": {"x": 1},
               "segments": [{"index": 0, "start": 0.0, "end": 3.0}]}
        with self.assertRaisesRegex(ValueError, "title"):
            apply_retakes_to_edl(edl, {"removals": []})
        edl2 = {"source": 123,
                "segments": [{"index": 0, "start": 0.0, "end": 3.0}]}
        with self.assertRaisesRegex(ValueError, "source"):
            apply_retakes_to_edl(edl2, {"removals": []})

    def test_retakes_surrogate_extra_refused(self):
        from reelforge.retakes import apply_retakes_to_edl
        edl = {"source": "take.mp4", "note": "\ud800",
               "segments": [{"index": 0, "start": 0.0, "end": 3.0}]}
        with self.assertRaises(ValueError):
            apply_retakes_to_edl(edl, {"removals": []})

    def test_counter_tiny_duration_single_event(self):
        from reelforge import motion
        ass = motion.counter_ass("total", 10, duration=0.001)
        kinetic = [ln for ln in ass.splitlines()
                   if ln.startswith("Dialogue:") and ",Kinetic," in ln]
        self.assertEqual(len(kinetic), 1)
        self.assertTrue(kinetic[0].endswith("}10"))

    def test_bar_positive_min_width(self):
        from reelforge import motion
        ass = motion.bar_chart_ass(
            "t", [("a", 1_000_000), ("b", 1)], duration=3.0)
        self.assertNotIn("l 0 0", ass)

    def test_kinetic_word_capped(self):
        from reelforge import motion
        from reelforge.core import Word
        ass = motion.kinetic_typography_ass([Word("oi", 0.0, 100.0)])
        self.assertNotIn("0:01:40", ass)

    def test_lower_third_message_limit(self):
        src = read("src/reelforge/motion.py")
        self.assertIn("max {_max_lines} fit the", src)


class PromptsScenesDistributeTests(unittest.TestCase):
    def test_category_whole_word(self):
        from reelforge.prompts import list_prompts
        self.assertEqual(list_prompts("a"), [])
        self.assertTrue(list_prompts("retencao"))

    def test_scene_seed_reduced(self):
        from reelforge.scenes import scene_preview_html
        html = scene_preview_html({
            "title": "T", "palette": "gold", "camera": "push",
            "seed": "ffffffffffffffff", "duration": 0.00001})
        self.assertNotIn("18446744073709551615", html)
        self.assertNotIn("1e-05", html)

    def test_pinned_comment_binary(self):
        from reelforge.core import Word
        from reelforge.distribute import seo_pack
        words = [Word("banco", 0.0, 0.4), Word("contrato", 0.5, 1.0)]
        comment = seo_pack(words)["pinned_comment"]
        self.assertIn("duas palavras", comment)


if __name__ == "__main__":
    unittest.main()
