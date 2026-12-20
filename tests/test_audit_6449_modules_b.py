"""Audit v6.4.49 (modules B) guards."""
import io
import json
import sys
import unittest
from unittest import mock

from reelforge import benchmark, cinema, mcp_server, motion, qa, scenes
from reelforge.core import Word, _short_repr
from reelforge.distribute import cover_ass, seo_pack
from reelforge.ecosystem import catalog
from reelforge.prompts import search_prompts
from reelforge.retakes import apply_retakes_to_edl


class ReprBlowupTests(unittest.TestCase):
    def test_shared_dag_and_giant_string(self):
        a = ["x"]
        for _ in range(30):
            a = [a, a]
        self.assertLessEqual(len(_short_repr(a)), 80)
        self.assertLessEqual(len(_short_repr("x" * 1_000_000)), 80)
        self.assertLessEqual(len(mcp_server._short(a)), 170)


class McpTests(unittest.TestCase):
    def test_schema_mirrors_runtime_caps(self):
        tools = {t["name"]: t["inputSchema"] for t in mcp_server.TOOLS}
        self.assertEqual(
            tools["reelforge_scenes_search"]["properties"]["term"]
            ["maxLength"], 200)
        self.assertEqual(
            tools["reelforge_ecosystem"]["properties"]["mode"]["enum"],
            [0, 1, 2, 3, None])
        plan = tools["reelforge_cinema_plan"]["properties"]
        self.assertEqual(plan["templates"]["maxItems"], 52)
        self.assertEqual(plan["title"]["maxLength"], 200)

    def test_search_reports_truncation(self):
        found = mcp_server.call_tool(
            "reelforge_scenes_search", {"term": "canvas"})
        self.assertGreater(found["total"], 20)
        self.assertTrue(found["truncated"])
        self.assertEqual(len(found["results"]), 20)

    def test_closed_stdout_clean_shutdown(self):
        class Closed(io.TextIOBase):
            def write(self, s):
                raise ValueError("closed")

            def flush(self):
                raise ValueError("closed")

        stdin = io.StringIO('{"jsonrpc":"2.0","id":1,"method":"ping"}\n')
        with mock.patch.object(sys, "stdin", stdin), \
                mock.patch.object(sys, "stdout", Closed()):
            self.assertEqual(mcp_server.serve(), 0)


class QaTests(unittest.TestCase):
    def test_absent_filler_words_not_ready(self):
        report = qa.self_check(
            edl={"segments": [{"start": 0, "end": 5}],
                 "source_duration": 6},
            analysis={"hook_first_3s": "oi", "words_per_minute": 150})
        self.assertEqual(report["verdict"], "review")
        self.assertTrue(any(
            c["check"] == "filler budget" and not c["pass"]
            for c in report["checks"]))

    def test_cta_checked_for_short_studio(self):
        report = qa.self_check(studio={"scenes": [{"job": "hook"}]})
        self.assertTrue(any(
            c["check"] == "CTA present" and not c["pass"]
            for c in report["checks"]))

    def test_cmx_validates_source_duration(self):
        with self.assertRaises(ValueError):
            qa.export_cmx3600(
                {"segments": [{"start": 0, "end": 5}],
                 "source_duration": "x"})

    def test_fcpxml_zero_frame_segment_refused(self):
        with self.assertRaises(ValueError):
            qa.export_fcpxml(
                {"segments": [{"start": 0, "end": 0.001}]}, fps=1)


class MotionTests(unittest.TestCase):
    def test_short_word_animation_within_event(self):
        ass = motion.kinetic_typography_ass(
            [Word("oi", 0, 0.15), Word("tchau", 0.15, 0.6)],
            style="cascade")
        self.assertIn(",0,150)", ass)

    def test_invisible_word_does_not_clamp_previous(self):
        ass = motion.kinetic_typography_ass(
            [Word("oi", 0, 1), Word("   ", 0.5, 0.6),
             Word("fim", 2, 3)])
        self.assertIn("0:00:01.00", ass)

    def test_counter_label_safe_zone(self):
        with self.assertRaises(ValueError):
            motion.counter_ass("ﬃ" * 80, 100, width=480, height=320)


class MiscModuleTests(unittest.TestCase):
    def test_prompts_search_category_and_alias(self):
        self.assertTrue(search_prompts("3D e CGI"))
        self.assertEqual(
            [p["id"] for p in search_prompts("doctor-sistema")],
            ["doctor-windows"])

    def test_scene_preview_resize_redraws(self):
        html = scenes.scene_preview_html(scenes.scene_library()[0])
        self.assertIn("devicePixelRatio", html)
        self.assertIn("done=true", html)

    def test_cinema_uses_clean_title(self):
        plan = cinema.build_plan("Produto", ["logo-resolve"])
        plan["scenes"][0]["title"] = "  Produto\n\nLançamento  "
        graph = cinema.ffmpeg_filtergraph(plan)
        self.assertIn("Produto Lançamento", graph)
        self.assertNotIn("Produto\\n", graph)

    def test_retakes_removed_duration_intersection(self):
        out = apply_retakes_to_edl(
            {"segments": [{"start": 0, "end": 50}],
             "source_duration": 100}, {"removals": []})
        self.assertEqual(out["removed_duration"], 0.0)
        with self.assertRaises(ValueError):
            apply_retakes_to_edl(
                {"segments": [{"start": 0, "end": 5}],
                 "blob": float("nan")}, {"removals": []})

    def test_distribute_url_hashtag_hook_cover(self):
        words = [Word(f"bit.ly/abc{i}", i, i + 0.5) for i in range(9)]
        words += [Word("segredo", 9, 9.5), Word("revelado", 9.5, 10)]
        pack = seo_pack(words, niche="×××")
        self.assertIn("segredo", pack["hook_first_line"])
        self.assertNotIn("#×××", pack["hashtags_exactly_5"])
        self.assertTrue(cover_ass(
            "ABCDEFGHIJKLMNO", width=3840, height=2160))

    def test_ecosystem_consent_and_stars_date(self):
        row = catalog()[0]
        self.assertTrue(row["consent_required_before_install"])
        self.assertEqual(row["stars_as_of"], "2026-12-18")

    def test_benchmark_row_length_validated(self):
        with mock.patch.dict(
                benchmark.PROJECTS,
                {"X": {"stars": 0, "prompt_library": 0,
                       "features": [True] * 21}}):
            with self.assertRaises(ValueError):
                benchmark.benchmark_report()


if __name__ == "__main__":
    unittest.main()
