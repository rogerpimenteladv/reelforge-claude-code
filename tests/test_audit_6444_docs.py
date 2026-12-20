"""v6.4.44 docs guards: mix prerequisite, retakes honesty, orphan-doc links."""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


class Audit6444Docs(unittest.TestCase):
    def test_mix_example_declares_music_prerequisite(self):
        t = read("docs/TRACKING-AUDIO.md")
        note = t.index("Prerequisite: `assets/music.mp3` does not ship with the repo")
        example = t.index("--music assets/music.mp3")
        self.assertLess(note, example)
        self.assertIn("your own licensed music file", t)
        self.assertIn("`work/base.mp4` is your rendered base video", t)
        self.assertIn("`work/studio.json` is your studio cue sheet", t)

    def test_studio_retakes_cell_is_proposals_only(self):
        t = read("docs/STUDIO.md")
        self.assertNotIn("repeated takes removed from the EDL", t)
        self.assertIn(
            "repeated takes proposed for removal — applied to a new "
            "cleaned EDL copy only with `--edl` and `-o`, never editing "
            "the original in place",
            t,
        )

    def test_orphan_docs_linked_from_both_readmes(self):
        en = read("README.md")
        pt = read("README.pt-BR.md")
        base = "https://github.com/rogerpimenteladv/reelforge-claude-code/blob/main/docs/"
        for label, doc in [
            ("Architecture", "ARCHITECTURE.md"),
            ("Tracking-audio", "TRACKING-AUDIO.md"),
            ("Windows guide", "WINDOWS-CLAUDE-CODE-DESKTOP.md"),
        ]:
            self.assertIn(f"[{label}]({base}{doc})", en)
            self.assertTrue((ROOT / "docs" / doc).is_file(), doc)
        for label, doc in [
            ("Arquitetura", "ARCHITECTURE.md"),
            ("Tracking-áudio", "TRACKING-AUDIO.md"),
            ("Guia Windows", "WINDOWS-CLAUDE-CODE-DESKTOP.md"),
        ]:
            self.assertIn(f"[{label}](docs/{doc})", pt)
            self.assertTrue((ROOT / "docs" / doc).is_file(), doc)

    def test_new_links_sit_in_top_link_row(self):
        # The links must be in the header link row (before the pipeline
        # image / Install section), not buried later in the file.
        for name, marker in [
            ("README.md", "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"),
            ("README.pt-BR.md", "docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"),
        ]:
            t = read(name)
            self.assertLess(t.index(marker), t.index("assets/pipeline.svg"), name)


if __name__ == "__main__":
    unittest.main()
