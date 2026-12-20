"""Guards for audit round 6.4.49 (dashboard front)."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6449(unittest.TestCase):
    def test_copytxt_origlabel_never_stale(self):
        # Always capture the current label before feedback (copyBusy
        # already blocks re-entry); a cached label from before a
        # language toggle must not be restored.
        self.assertIn("btn.dataset.origLabel=btn.textContent;", HTML)
        self.assertNotIn("if(!btn.dataset.origLabel)", HTML)
        # And drop it on restore so nothing stale survives.
        self.assertIn(
            "btn.textContent=btn.dataset.origLabel;"
            "delete btn.dataset.origLabel;"
            "delete btn.dataset.copyBusy",
            HTML,
        )

    def test_print_hides_canvas_forms_and_preview_controls(self):
        match = re.search(r"@media print\{.*?\}\}", HTML)
        self.assertIsNotNone(match)
        block = match.group(0)
        hide = block.split("{display:none")[0]
        for selector in (".scenePreview", ".demoState", "canvas",
                         "select", "input", ".check"):
            self.assertIn(selector, hide)

    def test_print_expands_faq_and_restores_state(self):
        self.assertIn('addEventListener("beforeprint"', HTML)
        self.assertIn('addEventListener("afterprint"', HTML)
        self.assertIn("_printOpen=ds.map(d=>d.open)", HTML)
        self.assertIn("ds.forEach(d=>{d.open=true})", HTML)
        self.assertIn("d.open=!!_printOpen[i]", HTML)
        self.assertIn("_printOpen=null", HTML)

    def test_roundrect_polyfill_and_rr_fallback(self):
        self.assertIn(
            "if(window.CanvasRenderingContext2D&&"
            "!CanvasRenderingContext2D.prototype.roundRect)",
            HTML,
        )
        self.assertIn(
            "CanvasRenderingContext2D.prototype.roundRect="
            "function(x,y,w,h){this.rect(x,y,w,h);};",
            HTML,
        )
        # Polyfill installed before the demo gallery runs.
        self.assertLess(
            HTML.index("prototype.roundRect=function"),
            HTML.index("const DEMOS=["),
        )
        self.assertIn(
            "function rr(c,x,y,w,h,r){c.beginPath();"
            "if(c.roundRect)c.roundRect(x,y,w,h,r);"
            "else c.rect(x,y,w,h);}",
            HTML,
        )

    def test_intersection_observer_guarded_in_galleries(self):
        # Both galleries (cinema demos + caption demos) must fall
        # back to drawing directly (onScreen defaults true).
        self.assertEqual(
            HTML.count('if("IntersectionObserver" in window){const io'),
            2,
        )
        self.assertNotIn("\nconst io=new IntersectionObserver", HTML)
        self.assertNotIn("\nconst ioCap=new IntersectionObserver", HTML)

    def test_gallery_draw_failure_isolated_per_card(self):
        self.assertEqual(
            HTML.count(
                "try{draw(s,dt);s.drawn=true;}"
                "catch(e){s.onScreen=false;}"
            ),
            2,
        )

    def test_caption_words_grammar(self):
        self.assertIn('["DE","UMA","TIMELINE"]', HTML)
        self.assertNotIn('["DE","UM","TIMELINE"]', HTML)

    def test_scenecount_live_region_count_only(self):
        # Live region announces only the count; the long button
        # instruction is static text outside it.
        self.assertIn(
            'id="sceneCount" tabindex="-1" aria-live="polite"', HTML)
        self.assertNotIn("Preview button: generic canvas preview"
                         " · Copy prompt button: copy prompt", HTML)
        self.assertNotIn("botão Preview: preview genérico em canvas"
                         " · botão Copiar prompt: copiar prompt\";",
                         HTML)
        hint = re.search(r'<p[^>]*id="sceneHint"[^>]*>([^<]+)</p>',
                         HTML)
        self.assertIsNotNone(hint)
        self.assertNotIn("aria-live", hint.group(0))
        self.assertIn("Preview", hint.group(1))
        self.assertIn("Copiar prompt", hint.group(1))
        # Hint is translatable via the i18n table.
        self.assertIn("Preview button: generic canvas preview"
                      " · Copy prompt button: copies the prompt",
                      HTML)

    def test_share_error_falls_back_to_copy_except_abort(self):
        self.assertIn(
            'catch(e){if(!e||e.name!=="AbortError")'
            'copyTxt(location.href,$("#shareBtn"));}}',
            HTML,
        )


if __name__ == "__main__":
    unittest.main()
