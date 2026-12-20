"""v6.4.51 code-A audit guards: quoted SAR normalize (the comma in
max() split the real FFmpeg filtergraph), mix metadata strip, and
FCPXML asset name/URI never leaking an absolute source path."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from reelforge import audio_mix, broll, qa, tracking  # noqa: E402

SAR_OK = ("scale=w='max(2,trunc(iw*if(gt(sar,0),sar,1)/2)*2)'"
          ":h=ih,setsar=1")
SAR_ROTATED_OK = ("scale=w=iw:"
                  "h='max(2,trunc(ih/if(gt(sar,0),sar,1)/2)*2)',setsar=1")
DETS = [{"t": 0, "x": 400, "y": 100, "w": 100, "h": 100}]


def _graph(command):
    return next(a for a in command if "scale=" in a)


class SarNormalizeQuotingTests(unittest.TestCase):
    def test_constants_quoted_and_sar_zero_guarded(self):
        for module in (broll, tracking):
            self.assertEqual(module.SAR_NORMALIZE, SAR_OK)
            # Expression commas live inside the quoted w='...':
            # an unquoted scale=max( / iw*sar is the broken form,
            # and gt(sar,0) keeps unknown SAR (0) off scale=w=0.
            self.assertNotIn("scale=max(", module.SAR_NORMALIZE)
            self.assertNotIn("iw*sar", module.SAR_NORMALIZE)
            self.assertIn("if(gt(sar,0),sar,1)", module.SAR_NORMALIZE)

    def test_broll_graph_uses_quoted_sar(self):
        plan = {"mode": "pip", "slots": [
            {"asset": "b.mp4", "start": 1.0, "end": 3.0, "mode": "pip"}]}
        graph = _graph(broll.build_broll_command("base.mp4", plan, "out.mp4"))
        self.assertIn(SAR_OK, graph)
        self.assertNotIn("scale=max(", graph)

    def test_tracking_graphs_quoted_plain_and_rotated(self):
        plain = tracking.crop_path(
            DETS, source_width=720, source_height=480,
            sample_aspect_ratio=4 / 3)
        graph = _graph(tracking.build_tracked_render_command(
            "in.mp4", "out.mp4", plain))
        self.assertIn(SAR_OK, graph)
        rotated = tracking.crop_path(
            DETS, source_width=720, source_height=480,
            rotation=90, sample_aspect_ratio=4 / 3)
        graph = _graph(tracking.build_tracked_render_command(
            "in.mp4", "out.mp4", rotated))
        self.assertIn(SAR_ROTATED_OK, graph)
        self.assertNotIn("scale=iw:max(", graph)
        self.assertNotIn("ih/sar", graph)  # sar=0 must not divide


class MixMetadataStripTests(unittest.TestCase):
    def test_mix_strips_metadata_and_chapters_before_output(self):
        command = audio_mix.build_mix_command("in.mp4", "out.mp4")
        strip = ["-map_metadata", "-1", "-map_chapters", "-1"]
        index = next(i for i in range(len(command) - 3)
                     if command[i:i + 4] == strip)
        self.assertLess(index, len(command) - 1)
        self.assertEqual(command[-1], "out.mp4")


class FcpxmlSourcePrivacyTests(unittest.TestCase):
    def _export(self, source):
        return qa.export_fcpxml({"source": source, "segments": [
            {"index": 0, "start": 0, "end": 2,
             "timeline_start": 0, "timeline_end": 2}]})

    def test_windows_absolute_source_never_leaks(self):
        # Also on POSIX: Path(r"C:\...") is one relative component
        # there, so this needs PureWindowsPath detection.
        out = self._export(r"C:\Users\Roger\Videos\clip final.mp4")
        self.assertIn('name="clip final.mp4"', out)
        self.assertIn('src="clip%20final.mp4"', out)
        self.assertNotIn("Roger", out)
        self.assertNotIn("C:", out)
        self.assertNotIn("\\", out)

    def test_posix_absolute_source_never_leaks(self):
        out = self._export("/home/roger/videos/clip.mp4")
        self.assertIn('name="clip.mp4"', out)
        self.assertIn('src="clip.mp4"', out)
        self.assertNotIn("/home/roger", out)

    def test_relative_sources_keep_relative_uri_basename_name(self):
        out = self._export("clips/a.mp4")
        self.assertIn('name="a.mp4"', out)
        self.assertIn('src="clips/a.mp4"', out)
        out = self._export(r"clips\a.mp4")
        self.assertIn('name="a.mp4"', out)
        self.assertIn('src="clips/a.mp4"', out)


if __name__ == "__main__":
    unittest.main()
