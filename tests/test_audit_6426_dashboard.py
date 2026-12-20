"""Guards for the v6.4.26 dashboard audit fixes."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
DASH = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6426(unittest.TestCase):
    def test_powershell_eap_restored_in_finally(self):
        self.assertIn("try {", DASH)
        self.assertIn("} finally { $ErrorActionPreference = $__rfPrevEAP }", DASH)

    def test_broll_plan_before_approval_pause(self):
        self.assertLess(DASH.index("broll scan --folder"),
                        DASH.index("PAUSA DE APROVAÇÃO"))
        self.assertEqual(DASH.count("broll scan --folder"), 1)
        self.assertIn("manifesto de licenças ANTES da pausa", DASH)

    def test_fear_greed_demo_fits(self):
        self.assertIn('measureText("ganância")', DASH)
        self.assertNotIn('bold 66px Arial";c.textAlign="left";c.fillText("ganância"', DASH)

    def test_narrow_viewport_modal_and_grid(self):
        self.assertIn("width:auto;height:auto;max-width:92vw", DASH)
        self.assertIn("minmax(min(240px,100%),1fr)", DASH)

    def test_lang_stays_pt_br_and_aria_translates(self):
        self.assertIn('document.documentElement.lang="pt-BR"', DASH)
        self.assertNotIn('lang==="en"?"en":"pt-BR"', DASH)
        self.assertIn("ptAria", DASH)
        self.assertIn("Block 1", DASH)

    def test_palette_accessible(self):
        self.assertIn('aria-modal="true" aria-label="Busca rápida"', DASH)
        self.assertIn('role="listbox"', DASH)
        self.assertIn('setAttribute("role","option")', DASH)
        self.assertIn("palReturnFocus", DASH)
        self.assertIn("palSel=0", DASH)

    def test_selected_state_not_color_only(self):
        self.assertIn('aria-pressed', DASH)
        self.assertIn('aria-current', DASH)

    def test_search_folds_accents(self):
        self.assertIn('normalize("NFD")', DASH)
        self.assertIn("fold(p.title", DASH)
        self.assertIn("fold(s.id", DASH)
        self.assertIn("fold2(d[0])", DASH)

    def test_copy_never_lies(self):
        self.assertIn("Não foi possível copiar", DASH)
        self.assertIn("Falhou — copie manualmente", DASH)
        self.assertNotIn("catch(e){}}", DASH.split("copyTxt")[1][:400])

    def test_localstorage_guarded_noscript_print_motion(self):
        self.assertIn('try{lang=localStorage.getItem', DASH)
        self.assertIn('try{localStorage.setItem', DASH)
        self.assertIn("<noscript>", DASH)
        self.assertIn(".reveal{opacity:1!important", DASH)
        self.assertIn('prefers-reduced-motion: reduce)").matches?"auto":"smooth"', DASH)

    def test_face_and_privacy_claims_qualified(self):
        self.assertNotIn("nunca sobre o rosto", DASH)
        self.assertNotIn("Rosto sempre descoberto", DASH)
        self.assertIn("processado pelo provedor do app", DASH)

    def test_install_card_codex_unambiguous(self):
        self.assertIn("Alternativa clone-primeiro", DASH)
        self.assertIn("não rode os dois caminhos", DASH)


if __name__ == "__main__":
    unittest.main()
