"""Audit v6.4.49 (CLI) guards: symlink ancestors, early output checks."""
import argparse
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from reelforge import cli


def _symlink(src, dst):
    try:
        os.symlink(src, dst, target_is_directory=True)
    except OSError:
        raise unittest.SkipTest("symlink not permitted")


class SymlinkAncestorTests(unittest.TestCase):
    def test_components_relative(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "real").mkdir()
            _symlink(root / "real", root / "link")
            cwd = os.getcwd()
            os.chdir(root)
            try:
                self.assertEqual(
                    cli._symlinked_components("link/frames"), ["link"])
                self.assertEqual(cli._symlinked_components("real/frames"), [])
            finally:
                os.chdir(cwd)

    def test_refuse_frames_through_ancestor(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "real").mkdir()
            _symlink(root / "real", root / "link")
            with self.assertRaises(ValueError):
                cli._refuse_symlink_frames(root / "link" / "frames", [])


class EarlyOutputTests(unittest.TestCase):
    def test_check_output_possible_dangling_parent(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            _symlink(root / "nope", root / "dangling")
            with self.assertRaises(ValueError):
                cli._check_output_possible(root / "dangling" / "out.mp4")

    def test_check_output_possible_reserved_name(self):
        with self.assertRaises(ValueError):
            cli._check_output_possible("CON.html")

    def test_validate_writable_reserved_name(self):
        with self.assertRaises(ValueError):
            cli._validate_writable_output(Path("CON.html"))

    def test_init_empty_directory(self):
        with self.assertRaises(ValueError) as ctx:
            cli.cmd_init(argparse.Namespace(directory=""))
        self.assertIn("must not be empty", str(ctx.exception))

    def test_preview_out_dir_file_before_probe(self):
        with tempfile.TemporaryDirectory() as td:
            f = Path(td) / "file"
            f.write_text("x", encoding="utf-8")
            args = argparse.Namespace(
                out_dir=str(f), source="in.mp4", times="1",
                no_safe_zones=False)
            with mock.patch.object(
                    cli, "probe", side_effect=AssertionError("probed")):
                with self.assertRaises(ValueError) as ctx:
                    cli.cmd_preview(args)
            self.assertIn("not a directory", str(ctx.exception))

    def test_transcribe_directory_source_message(self):
        with tempfile.TemporaryDirectory() as td:
            args = argparse.Namespace(
                output=str(Path(td) / "t.json"), source=td,
                model="base", language="pt")
            with self.assertRaises((ValueError, FileNotFoundError)) as ctx:
                cli.cmd_transcribe(args)
            self.assertNotIn("transcribe source not found", str(ctx.exception))

    def test_approval_reserved_output_before_probe(self):
        args = argparse.Namespace(
            output="CON.html", source="in.mp4", edl=None)
        with mock.patch.object(
                cli, "probe", side_effect=AssertionError("probed")):
            with self.assertRaises(ValueError):
                cli.cmd_approval(args)


class BrollUnmatchedWarningTests(unittest.TestCase):
    def _run(self, slots):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            plan = root / "plan.json"
            plan.write_text(json.dumps({"slots": slots}), encoding="utf-8")
            args = argparse.Namespace(
                action="render", base=str(root / "base.mp4"),
                plan=str(plan), output=str(root / "out.mp4"),
                transcript=None, catalog=None, folder=None, edl=None,
                mode=None, every=None, preset=None, dry_run=True,
                render_timeout=None)
            err = io.StringIO()
            with mock.patch.object(
                    cli.broll_mod, "build_broll_command",
                    return_value=["ffmpeg", "out.mp4"]):
                with contextlib.redirect_stderr(err), \
                        contextlib.redirect_stdout(io.StringIO()):
                    cli.cmd_broll(args)
            return err.getvalue()

    def test_all_slots_without_asset_warns(self):
        err = self._run([{"start": 0, "end": 1, "asset": None},
                         {"start": 1, "end": 2, "asset": None}])
        self.assertIn("all 2 b-roll slots have no asset", err)

    def test_mixed_slots_warns(self):
        err = self._run([{"start": 0, "end": 1, "asset": None},
                         {"start": 1, "end": 2, "asset": "a.mp4"}])
        self.assertIn("1 of 2 b-roll slots", err)


if __name__ == "__main__":
    unittest.main()
