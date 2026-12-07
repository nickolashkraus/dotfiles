"""Ensure the account installer keeps local choices and conflicting files."""

import os
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

CODEX = Path(__file__).resolve().parents[1]


class Install(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.profile = self.home / ".codex"
        self.config = self.profile / "config.toml"

    def install(self):
        return subprocess.run(
            [sys.executable, CODEX / "install"],
            env={"HOME": str(self.home), "PATH": os.defpath},
            check=False,
            capture_output=True,
            text=True,
        )

    def test_clean_home_and_local_overrides(self):
        installed = self.install()
        self.assertEqual(installed.returncode, 0, installed.stderr)
        self.assertEqual(self.config.read_bytes(), (CODEX / "config.toml").read_bytes())
        self.assertEqual((self.profile / "hooks").resolve(), CODEX / "hooks")
        self.config.write_text('# keep\nmodel = "local"\n[settings]\nenabled = true\n')
        installed = self.install()
        self.assertEqual(installed.returncode, 0, installed.stderr)
        actual = tomllib.loads(self.config.read_text())
        self.assertEqual(actual["model"], "local")
        self.assertEqual(actual["settings"], {"enabled": True})
        self.assertIn("# keep", self.config.read_text())
        self.assertIn("approval_policy", actual)

    def test_link_conflict_preserves_existing_profile(self):
        self.profile.mkdir()
        self.config.write_text('model = "local"\n')
        hooks = self.profile / "hooks.json"
        hooks.write_text("local")
        result = self.install()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("conflict", result.stderr)
        self.assertEqual(hooks.read_text(), "local")
        self.assertEqual(self.config.read_text(), 'model = "local"\n')
        self.assertFalse((self.profile / "AGENTS.md").exists())
