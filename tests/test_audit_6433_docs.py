"""Guards for the v6.4.33 docs fixes.

--render-timeout scope is derived from the CLI parser itself, so the
docs cannot silently drift from the subcommands that accept the flag.
"""
import argparse
import pathlib
import re
import unittest

from reelforge.cli import build_parser

ROOT = pathlib.Path(__file__).resolve().parent.parent

NUMBER_WORDS_EN = {7: "seven", 8: "eight", 9: "nine", 10: "ten",
                   11: "eleven", 12: "twelve"}
NUMBER_WORDS_PT = {7: "sete", 8: "oito", 9: "nove", 10: "dez",
                   11: "onze", 12: "doze"}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def flat(text):
    return re.sub(r"\s+", " ", text)


def render_timeout_commands():
    """Subcommand names whose parser accepts --render-timeout."""
    parser = build_parser()
    subparsers = next(
        action for action in parser._actions
        if isinstance(action, argparse._SubParsersAction))
    names = []
    for name, sub in subparsers.choices.items():
        if any("--render-timeout" in action.option_strings
               for action in sub._actions):
            names.append(name)
    return names


def timeout_window(text):
    """Text around the --render-timeout mention (the scope list)."""
    idx = text.index("--render-timeout")
    return flat(text[max(0, idx - 200):idx + 700])


class Docs6433(unittest.TestCase):
    def test_render_timeout_scope_matches_parser(self):
        commands = render_timeout_commands()
        # Sanity: the flag exists on more than the rendering commands.
        self.assertGreaterEqual(len(commands), 7)
        for rel, words in (("README.md", NUMBER_WORDS_EN),
                           ("docs/ARCHITECTURE.md", NUMBER_WORDS_EN),
                           ("README.pt-BR.md", NUMBER_WORDS_PT)):
            window = timeout_window(read(rel))
            for name in commands:
                self.assertRegex(
                    window, r"(?<![\w-])" + re.escape(name) + r"(?![\w-])",
                    f"{rel}: --render-timeout scope omits {name}")
            self.assertIn(words[len(commands)], window.lower(),
                          f"{rel}: count word for {len(commands)} commands")

    def test_render_timeout_transcribe_qualification(self):
        for rel in ("README.md", "docs/ARCHITECTURE.md"):
            window = timeout_window(read(rel))
            self.assertIn("bounds only the FFmpeg audio extraction",
                          window, rel)
            self.assertIn("not the Whisper inference", window, rel)
        window = timeout_window(read("README.pt-BR.md"))
        self.assertIn("cobre só a extração de áudio pelo FFmpeg", window)
        self.assertIn("não a inferência do Whisper", window)

    def test_windows_setup_includes_git(self):
        doc = flat(read("docs/WINDOWS-CLAUDE-CODE-DESKTOP.md"))
        self.assertIn("checks Git/Python/FFmpeg first", doc)
        idx = doc.index("`-Install` uses winget")
        segment = doc[idx:idx + 200]
        for package in ("Git.Git", "Python.Python.3.12", "Gyan.FFmpeg"):
            self.assertIn(package, segment)


if __name__ == "__main__":
    unittest.main()
