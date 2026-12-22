"""Guards for audit-loop v6.4.30 dashboard findings."""
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "docs" / "index.html") \
    .read_text(encoding="utf-8")


class Audit6430Dashboard(unittest.TestCase):
    def test_qa_review_is_pause_not_block_failure(self):
        self.assertIn("QA verdict=review", HTML)
        self.assertIn("$LASTEXITCODE -eq 1", HTML)

    def test_preview_times_and_portrait_wording(self):
        self.assertIn("previewTimes", HTML)
        self.assertNotIn("não é vertical", HTML)
        self.assertIn("fora do 9:16", HTML)

    def test_pause_lists_broll_and_caption_truth(self):
        self.assertIn("work/broll.json", HTML)
        self.assertIn("o approval não lê o ASS", HTML)
        self.assertIn("--captions work/captions.ass", HTML)

    def test_prompt_warnings_and_tracking_extra(self):
        self.assertIn('reelforge-claude-code[tracking]', HTML)
        self.assertNotIn("pip install opencv-python", HTML)
        self.assertIn("não há capa ASS nem SEO", HTML)

    def test_music_preflight_and_version_check(self):
        self.assertIn("Test-Path assets/music.mp3", HTML)
        self.assertIn("versão instalada deve ser >=", HTML)

    def test_footer_disclosure_and_palette(self):
        self.assertIn("localStorage", HTML)
        self.assertNotIn("nenhum dado do visitante é enviado", HTML)
        self.assertIn("#palette .box{max-height:80vh;overflow:auto", HTML)

    def test_claim_qualifiers(self):
        self.assertIn("commit pinado de cada repositório, verificado em 2026-12-20", HTML)
        self.assertIn("o primeiro em 00:00", HTML)  # v6.4.35 supersedes v6.4.32
        self.assertIn("se o pipx já estiver instalado", HTML)


if __name__ == "__main__":
    unittest.main()
