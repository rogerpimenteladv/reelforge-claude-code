"""Guards: audit loop v6.4.37 dashboard findings."""
import json
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HTML = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")


class Dashboard6437(unittest.TestCase):
    def test_scene_preview_uses_format_ratio_key(self):
        # scenes.json formats are "9:16 1080x1920" etc.; indexing the
        # _dims map (keyed "9:16"/"16:9"/"1:1") with the full string
        # always missed and fell back to 360x640.
        m = re.search(r'const _dims=\{([^}]+)\}'
                      r'\[String\(s\.format\)\.split\(" "\)\[0\]\]', HTML)
        self.assertIsNotNone(m, "_dims must key on the ratio token only")
        keys = set(re.findall(r'"([^"]+)":\[', m.group(1)))
        self.assertTrue(keys)
        data = json.loads((ROOT / "docs" / "scenes.json").read_text(
            encoding="utf-8"))
        formats = {scene["format"] for scene in data["scenes"]}
        self.assertTrue(formats)
        for fmt in formats:
            self.assertIn(fmt.split(" ")[0], keys,
                          f"derived key for format {fmt!r} not in _dims")
        # Display box must follow the chosen dims, not the CSS default.
        self.assertIn('_sc.style.aspectRatio=_dims[0]+"/"+_dims[1]', HTML)

    def test_caption_gallery_redraws_after_photo_loads(self):
        # Reduced-motion / quickly-paused cards draw once (s.drawn=true)
        # possibly before the photo decodes; without an onload redraw
        # they kept the flat fallback background forever.
        start = HTML.index("animated caption gallery")
        section = HTML[start:]
        onload = section.index("im.onload=()=>{s.drawn=false;if(s.el&&s.el._rfKick)s.el._rfKick()}")
        src = section.index("im.src=img.src")
        # Handler must be registered before src is assigned (a cached
        # or data-URI image could otherwise finish first) and after s
        # exists, since the closure writes s.drawn.
        self.assertLess(section.index("const s={"), onload)
        self.assertLess(onload, src)

    def test_all_cinema_demo_titles_have_i18n_keys(self):
        # Every DEMOS title must resolve through I18N on the EN toggle;
        # a missing key fell back to the PT title and mixed languages
        # in the canvas/copy/toggle aria-labels built from it.
        demos = HTML[HTML.index("const DEMOS=["):]
        demos = demos[:demos.index("];")]
        titles = re.findall(r'\["([^"]+)","reelforge cinema render',
                            demos)
        self.assertEqual(len(titles), 28)
        i18n_block = HTML[HTML.index("const I18N={"):]
        i18n_block = i18n_block[:i18n_block.index("};")]
        i18n = dict(re.findall(r'"([^"]+)":"([^"]*)"', i18n_block))
        for title in titles:
            self.assertIn(title, i18n,
                          f"demo title {title!r} has no I18N key")
        # The four PT/mixed titles must actually change in EN.
        for pt in ("Prompt → produto", "Chat → calendário",
                   "Glass orb + galeria", "Timeline + custo"):
            self.assertNotEqual(i18n[pt], pt)
        # Toggle aria-label is rebuilt from the translated title, not
        # left with the PT suffix by the generic ARIA_PRE prefix swap.
        self.assertIn('card.querySelector(".demoToggle")', HTML)
        self.assertIn('playing?"Pause demo: ":"Resume demo: "', HTML)
        self.assertIn('playing?"Pausar demo: ":"Retomar demo: "', HTML)

    def test_voice_template_powershell_and_out_dir(self):
        voice = (ROOT / "docs" / "VOICE.md").read_text(encoding="utf-8")
        template = re.search(r"```python\n(.*?)```", voice, re.S).group(1)
        # Backslash line continuation breaks in PowerShell; the usage
        # must be one line valid in both PowerShell and POSIX shells.
        self.assertNotIn(" \\\n", template)
        self.assertIn(
            "py openvoice_convert.py --reference input/voz.wav "  # v6.4.45: py/python3, never bare python
            "--converter-dir checkpoints_v2/converter "
            "--base-dir work/base --out-dir work", template)
        # Speaker-embedding dir derives from --out-dir, never hardcoded.
        self.assertNotIn('target_dir="work/se"', template)
        self.assertIn('se_dir = out_dir / "se"', template)
        self.assertIn("out_dir = Path(args.out_dir)", template)
        self.assertEqual(template.count("target_dir=str(se_dir)"), 2)
        # The documented template must at least be valid Python.
        compile(template, "openvoice_convert.py", "exec")


if __name__ == "__main__":
    unittest.main()
