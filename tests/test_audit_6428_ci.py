"""Traps for the v6.4.28 CI/workflow fixes.

Guards against regressions to Node 20-era action majors, losing the
cross-OS render smoke / installer-syntax coverage, dropping Python 3.13
from the matrix, publishing a version that does not match pyproject.toml,
and losing least-privilege permissions / timeouts / concurrency in CI.
"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CI = ROOT / ".github" / "workflows" / "ci.yml"
PUBLISH = ROOT / ".github" / "workflows" / "publish.yml"


def _read(path):
    return path.read_text(encoding="utf-8")


def _load_yaml(path):
    try:
        import yaml
    except ImportError:
        return None
    return yaml.safe_load(_read(path))


def _triggers(doc):
    # PyYAML (YAML 1.1) parses the bare key `on:` as boolean True.
    return doc.get("on", doc.get(True, {})) or {}


class ActionMajorsTest(unittest.TestCase):
    def test_no_node20_era_action_majors(self):
        for path in (CI, PUBLISH):
            text = _read(path)
            self.assertNotIn("actions/checkout@v4", text, path.name)
            self.assertNotIn("actions/setup-python@v5", text, path.name)

    def test_checkout_and_setup_python_on_v7(self):
        # v7 is the current Node 24-native major for both actions
        # (checkout v7.0.1, setup-python v7.1.0 as of 2026-12), pinned
        # by full commit SHA with the version in a trailing comment
        # (v6.4.30) so a moved tag cannot change CI under us.
        for path in (CI, PUBLISH):
            text = _read(path)
            self.assertRegex(
                text, r"actions/checkout@[0-9a-f]{40} # v7\.\d+\.\d+",
                path.name)
            self.assertRegex(
                text, r"actions/setup-python@[0-9a-f]{40} # v7\.\d+\.\d+",
                path.name)
            self.assertNotIn("actions/checkout@v7", text, path.name)
            self.assertNotIn("actions/setup-python@v7", text, path.name)


class CiWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(CI)
        cls.doc = _load_yaml(CI)

    def test_python_matrix_includes_313(self):
        self.assertIn('"3.13"', self.text)
        if self.doc:
            versions = self.doc["jobs"]["test"]["strategy"]["matrix"]["python"]
            self.assertEqual([str(v) for v in versions], ["3.11", "3.12", "3.13", "3.14"])

    def test_least_privilege_permissions(self):
        self.assertRegex(self.text, r"(?m)^permissions:\s*\n\s+contents: read\s*$")
        if self.doc:
            self.assertEqual(self.doc["permissions"], {"contents": "read"})

    def test_concurrency_cancels_except_main(self):
        self.assertIn("concurrency:", self.text)
        self.assertIn("github.ref", self.text)
        self.assertIn("cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}", self.text)

    def test_every_job_has_timeout(self):
        if self.doc:
            for name, job in self.doc["jobs"].items():
                self.assertIn("timeout-minutes", job, name)
        else:
            self.assertEqual(
                len(re.findall(r"(?m)^\s+timeout-minutes:", self.text)), 3
            )

    def test_render_smoke_covers_all_three_os(self):
        if self.doc:
            oses = self.doc["jobs"]["render-smoke"]["strategy"]["matrix"]["os"]
            self.assertEqual(
                sorted(oses),
                ["macos-latest", "ubuntu-latest", "windows-latest"],
            )
        # Per-OS FFmpeg install, conditional on the runner OS.
        self.assertIn("apt-get install -y ffmpeg", self.text)
        self.assertIn("brew install ffmpeg", self.text)
        self.assertIn("choco install ffmpeg", self.text)
        for cond in ("runner.os == 'Linux'", "runner.os == 'macOS'", "runner.os == 'Windows'"):
            self.assertIn(cond, self.text)
        # The render script itself is POSIX; Windows must run it via bash.
        self.assertRegex(self.text, r"Synthesize, plan, caption, render, verify\s*\n\s+shell: bash")

    def test_installer_syntax_job_parses_without_executing(self):
        self.assertIn("installer-syntax:", self.text)
        self.assertIn("Parser]::ParseFile", self.text)
        self.assertIn("install.ps1", self.text)
        self.assertIn("sh -n install.sh", self.text)
        self.assertIn("bash -n install.sh", self.text)
        # Parse-only: no step may actually run either installer.
        self.assertNotRegex(self.text, r"(?m)^\s+run:.*\./install\.(sh|ps1)")
        self.assertNotRegex(self.text, r"(?m)^\s+run:.*bash install\.sh\b(?! -n)")


class PublishWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = _read(PUBLISH)
        cls.doc = _load_yaml(PUBLISH)

    def test_tag_must_match_pyproject_version(self):
        self.assertIn("pyproject.toml", self.text)
        self.assertIn("RELEASE_TAG", self.text)
        self.assertIn("github.event.release.tag_name", self.text)
        self.assertIn("refusing to publish", self.text)

    def test_dispatch_requires_version_confirmation(self):
        self.assertIn("confirm_version", self.text)
        self.assertIn("CONFIRM_VERSION", self.text)
        if self.doc:
            inputs = _triggers(self.doc)["workflow_dispatch"]["inputs"]
            self.assertTrue(inputs["confirm_version"]["required"])

    def test_trusted_publishing_and_minimal_permissions(self):
        # v6.4.29: pinned by commit SHA, no moving branch.
        self.assertRegex(self.text, r"pypa/gh-action-pypi-publish@[0-9a-f]{40}")
        self.assertIn("id-token: write", self.text)
        self.assertIn("contents: read", self.text)
        self.assertNotIn("PYPI_API_TOKEN", self.text)
        if self.doc:
            perms = self.doc["jobs"]["publish"]["permissions"]
            self.assertEqual(perms, {"actions": "read", "id-token": "write"})

    def test_publish_job_has_timeout(self):
        self.assertIn("timeout-minutes:", self.text)


if __name__ == "__main__":
    unittest.main()
