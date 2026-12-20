"""Guards v6.4.41 docs: remapped SRT needs transcript + --edl; the approval
sheet shows midpoint source frames only (no safe-zone overlay/captions)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
FULL_SRT = ("reelforge captions work/transcript.json --edl work/edl.json "
            "--format srt -o work/captions.srt")
SRT_FILES = ["README.md", "README.pt-BR.md", "docs/FLOW.md",
             "docs/PROMPT-BANK.md", "src/reelforge/prompts.py"]
# Historical logs may quote the old wording; they are not instructions.
HISTORICAL = {"AUDIT-LOOP.md", "CHANGELOG.md"}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class Docs6441(unittest.TestCase):
    def test_no_bare_captions_format_srt(self):
        # `captions --format srt` alone is rejected by argparse (transcript
        # is required) and without --edl nothing is remapped.
        for rel in SRT_FILES:
            with self.subTest(rel=rel):
                text = read(rel)
                self.assertNotIn("captions --format srt", text)
                for m in re.finditer(r"captions[^\n`]*--format srt", text):
                    self.assertIn("--edl", m.group(0), (rel, m.group(0)))

    def test_full_remapped_srt_command_present(self):
        for rel in SRT_FILES:
            with self.subTest(rel=rel):
                self.assertIn(FULL_SRT, read(rel))
        self.assertEqual(read("docs/FLOW.md").count(FULL_SRT), 3)

    def test_approval_sheet_not_credited_with_safe_zones(self):
        for path in sorted((ROOT / "docs").glob("*.md")):
            if path.name in HISTORICAL:
                continue
            flat = re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))
            for sentence in re.split(r"(?<=[.;]) ", flat):
                low = sentence.lower()
                if "approval" not in low or "safe zone" not in low:
                    continue
                # Correct QA checklists name approval and safe zones as
                # separate items (alongside caption sync); explicit
                # negations and preview attribution are also fine.
                if "caption sync" in low or "no safe-zone" in low \
                        or "sem safe" in low or "preview" in low:
                    continue
                self.fail(f"{path.name}: approval credited with safe "
                          f"zones: {sentence[:200]}")

    def test_studio_approval_comment_is_honest(self):
        studio = read("docs/STUDIO.md")
        self.assertIn("one midpoint source frame per segment", studio)
        self.assertIn("no safe-zone overlay and no burned captions", studio)
        self.assertIn("reelforge preview on the rendered MP4", studio)


if __name__ == "__main__":
    unittest.main()
