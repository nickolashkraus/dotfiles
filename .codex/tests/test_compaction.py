"""Write and restore Codex compact events through both hooks."""

import concurrent.futures
import datetime
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CODEX = Path(__file__).resolve().parents[1]


class Compaction(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.cwd = self.home / "example/master"
        self.cwd.mkdir(parents=True)
        # A bare repository with a linked worktree has these directory entries.
        (self.cwd / ".git").touch()
        (self.cwd.parent / "HEAD").touch()
        self.logs = self.home / "nickolashkraus/agent-os/master/notes/logs"
        tools = self.home / "bin"
        tools.mkdir()
        for name in ("git", "gh"):
            script = tools / name
            script.write_text("#!/bin/sh\nexit 1\n")
            script.chmod(0o700)
        (tools / "python3").symlink_to(sys.executable)
        (tools / "jq").symlink_to(shutil.which("jq"))
        self.env = {"HOME": str(self.home), "PATH": f"{tools}:{os.defpath}"}

    def write(self, session, summary):
        event = {
            "cwd": str(self.cwd),
            "session_id": session,
            "compact_summary": summary,
        }
        subprocess.run(
            [CODEX.parent / ".claude/hooks/post-compact-log.sh"],
            check=True,
            input=json.dumps(event),
            env=self.env,
            capture_output=True,
            text=True,
        )

    def restore(self):
        result = subprocess.run(
            [sys.executable, CODEX / "hooks/session-start-state.py"],
            input=json.dumps({"cwd": str(self.cwd), "source": "startup"}),
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout

    def test_sessions_share_minute_and_id_prefix(self):
        first = "12345678-0001"
        second = "12345678-0002"
        fallback = "Final reply preserved."
        free_form = "Free-form summary preserved."
        # Compactions may create the same daily log concurrently.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = (
                pool.submit(self.write, first, fallback),
                pool.submit(self.write, second, free_form),
            )
            for job in jobs:
                job.result()
        self.write(second, free_form)
        # Make the same-minute assertion deterministic if a minute rolled over.
        (log,) = self.logs.rglob("*.md")
        actual = log.read_text()
        self.assertEqual(actual.count("**Summary**: "), 3)
        self.assertEqual(actual.count("\n## "), 3)
        self.assertEqual(len(re.findall(r"(?m)^# ", actual)), 1)
        log.write_text(re.sub(r"(?m)^## \d{2}:\d{2}", "## 12:00", actual))
        restored = self.restore()
        self.assertEqual(restored.count("Final reply preserved."), 1)
        self.assertEqual(restored.count("Free-form summary preserved."), 1)

    def test_writer_waits_for_log_lock(self):
        now = datetime.datetime.now()
        day = self.logs / now.strftime("%Y/%m/%Y-%m-%d.md")
        day.parent.mkdir(parents=True)
        summary = "Waited for the lock."
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            with day.open("a+") as log:
                fcntl.flock(log, fcntl.LOCK_SH)
                writer = pool.submit(self.write, "locked", summary)
                with self.assertRaises(concurrent.futures.TimeoutError):
                    writer.result(timeout=3)
                self.assertEqual(day.read_text(), "")
            writer.result(timeout=30)
        self.assertIn("**Summary**: Waited for the lock.", day.read_text())

    def test_legacy_short_id_and_unlabeled_summary(self):
        day = self.logs / "2026/01/2026-01-01.md"
        day.parent.mkdir(parents=True)
        day.write_text(
            "# 2026-01-01\n\n## 15:04 | master | abcd1234\n\nWorked on example today.\n"
        )
        self.assertIn("Work: Worked on example today.", self.restore())
