"""Guards v6.4.38 dashboard/docs: prompt equivalence, a11y, honest docs."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(rel):
    return " ".join(read(rel).split())


class Dashboard6438(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dash = read("docs/index.html")

    def test_prompt_doctor_is_warning_not_abort(self):
        self.assertIn("doctor com exit≠0 é aviso, não aborto", self.dash)
        self.assertIn("só pare se faltar algo que as opções marcadas exigem", self.dash)
        self.assertNotIn("pare no primeiro erro; confira no JSON do doctor", self.dash)

    def test_prompt_plan_includes_overlays_and_final_chain(self):
        self.assertIn("Monte o plano antes da pausa", self.dash)
        self.assertIn("título work/title.ass", self.dash)
        self.assertIn("lower-third work/lower.ass", self.dash)
        self.assertIn("kinetic work/kinetic.ass", self.dash)
        self.assertIn("output/final.mp4 → output/final-broll.mp4 → output/final-mix.mp4", self.dash)
        self.assertIn("preview ${current} --times", self.dash)
        self.assertIn("probe ${current} final", self.dash)

    def test_demo_pause_aria_pressed(self):
        # State lives in the aria-label now (aria-pressed was
        # ambiguous); the label names the action it will take.
        self.assertIn('playing?"Pause demo: ":"Resume demo: "', self.dash)
        self.assertIn('removeAttribute("aria-pressed")', self.dash)

    def test_focus_not_lost(self):
        self.assertIn('id="pipeDetail" aria-live="polite"', self.dash)
        self.assertIn('btn.setAttribute("aria-disabled","true")', self.dash)
        self.assertNotIn("btn.disabled=true", self.dash)
        self.assertIn('h.focus({preventScroll:true})', self.dash)


class Docs6438(unittest.TestCase):
    def test_git_in_manual_prereqs(self):
        for rel in ("README.md", "docs/FLOW.md", "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"):
            self.assertIn("install Git, Python 3.11+ and FFmpeg manually first", flat(rel), rel)
        self.assertIn("instale Git, Python 3.11+ e FFmpeg manualmente antes", flat("README.pt-BR.md"))
        for rel in ("README.md", "docs/FLOW.md", "CLAUDE.md"):
            self.assertIn("only needed if usable Git", flat(rel), rel)
        self.assertIn("só é necessário se faltar Git utilizável", flat("README.pt-BR.md"))

    def test_dry_run_by_action_not_subcommand(self):
        for rel in ("README.md", "AGENTS.md", "CLAUDE.md", "docs/ARCHITECTURE.md",
                    "docs/COMPARISON.md", "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"):
            t = flat(rel)
            self.assertIn("broll render", t, rel)
            self.assertIn("other dry-run actions print json, a message or the plan", t.lower(), rel)
            self.assertNotIn("render/batch/broll/mix/tracking/cinema/extract-audio", t, rel)
        pt = flat("README.pt-BR.md")
        self.assertIn("outras ações com dry-run exibem JSON, mensagem ou o plano", pt)

    def test_brainstorm_model_download_qualified(self):
        t = flat("docs/BRAINSTORM.md")
        self.assertIn("Whisper model downloads once on first use", t)
        self.assertNotIn("100% on-device", t)

    def test_cinema_list_is_examples(self):
        self.assertIn("examples include: morph-blob hero", flat("README.md"))
        self.assertIn("exemplos incluem: morph-blob hero", flat("README.pt-BR.md"))


if __name__ == "__main__":
    unittest.main()
