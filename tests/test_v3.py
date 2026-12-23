import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge.core import Word, to_ass
from reelforge.distribute import cover_ass, seo_pack
from reelforge.mcp_server import call_tool, handle
from reelforge.qa import approval_sheet_html, export_cmx3600, export_fcpxml, self_check
from reelforge.styles import GRADES, STYLES, get_style

EDL = {"source": "take.mp4", "source_duration": 10.0, "edited_duration": 6.0,
       "segments": [{"index": 0, "start": 0.0, "end": 3.0},
                    {"index": 1, "start": 5.0, "end": 8.0}]}


class StyleTests(unittest.TestCase):
    def test_24_styles_complete_recipes(self):
        self.assertEqual(len(STYLES), 24)
        for style in STYLES.values():
            self.assertIn(style["grade"], GRADES)
            self.assertTrue(style["caption_style"])
        self.assertEqual(get_style("autoridade-ouro")["grade"], "cinematic-gold")


class QaExportTests(unittest.TestCase):
    def test_self_check_ready(self):
        report = self_check(
            edl=EDL,
            analysis={"hook_first_3s": "Você assinou.", "words_per_minute": 160,
                      "filler_words": {"um": 1}},
            studio={"scenes": [{"job": "hook", "text": "Você assinou."},
                               {"job": "explain", "text": "O contrato."},
                               {"job": "cta", "text": "Salva e envia."}]},
            captions_ass=to_ass([Word("Você", 0.0, 0.5),
                                 Word("assinou.", 0.5, 1.0)]))
        self.assertEqual(report["verdict"], "ready")

    def test_timeline_exports(self):
        cmx = export_cmx3600(EDL)
        self.assertIn("001  AX", cmx)
        self.assertIn("00:00:03:00", cmx)
        xml = export_fcpxml(EDL)
        self.assertIn("<fcpxml", xml)
        self.assertIn('offset="90/30s"', xml)

    def test_approval_sheet(self):
        page = approval_sheet_html(EDL, ["a.jpg", "b.jpg"])
        self.assertIn("approval sheet", page)
        self.assertIn("2 segments", page)


class DistributeTests(unittest.TestCase):
    def test_cover_and_seo(self):
        self.assertIn("VOCÊ ASSINOU", cover_ass("Você assinou sem ler"))
        words = [Word("banco", 0.0, 0.4), Word("contrato", 0.5, 1.0),
                 Word("banco", 1.1, 1.5), Word("juros", 1.6, 2.0)]
        pack = seo_pack(words)
        self.assertEqual(len(pack["hashtags_exactly_5"]), 5)
        self.assertIn("banco", pack["seo_keywords"])


class McpTests(unittest.TestCase):
    def test_protocol_and_tools(self):
        init = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        self.assertEqual(init["result"]["serverInfo"]["name"],
                         "reelforge-claude-code")
        listing = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(listing["result"]["tools"]), 9)
        stats = call_tool("reelforge_stats", {})
        self.assertEqual(stats["counted_total"], 868)
        self.assertEqual(len(call_tool("reelforge_styles", {})), 24)


if __name__ == "__main__":
    unittest.main()
