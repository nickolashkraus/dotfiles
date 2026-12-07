"""Check the Codex compaction adapter against synthetic and real rollouts."""

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

SCRIPT = Path(__file__).resolve().parents[1] / "hooks/post-compact-log.py"
spec = importlib.util.spec_from_file_location("compact_adapter", SCRIPT)
adapter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(adapter)
SESSIONS = Path.home() / ".codex/sessions/2026/12"


def row(kind, **payload):
    return json.dumps({"type": kind, "payload": payload}).encode() + b"\n"


def user(text, kind="user.text"):
    return row(
        "response_item",
        type="message",
        role="user",
        internal_chat_message_metadata_passthrough={"content_item_kinds": [kind]},
        content=[{"type": "input_text", "text": text}],
    )


def mark(turn, native=""):
    return row(
        "compacted", message=native, resume_metadata={"last_started_turn_id": turn}
    )


class PostCompactLog(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.path = self.temp / "rollout.jsonl"
        self.session = str(uuid4())
        self.event = {
            "session_id": self.session,
            "turn_id": "current",
            "trigger": "auto",
            "model": "test",
            "cwd": "/some/project",
            "hook_event_name": "PostCompact",
            "transcript_path": str(self.path),
        }
        self.meta = row("session_meta", id=self.session, source="cli")

    def hook(self, event, *args):
        env = {
            **os.environ,
            "CODEX_HOME": str(self.temp / "codex"),
            "CLAUDE_COMPACT_LOG_DIR": str(self.temp / "logs"),
        }
        return subprocess.run(
            [sys.executable, SCRIPT, *args],
            input=json.dumps(event),
            text=True,
            capture_output=True,
            timeout=10,
            env=env,
            check=False,
        )

    def entries(self, wait=0):
        deadline = time.monotonic() + wait
        while True:
            logs = list((self.temp / "logs").glob("*/*/*.md"))
            if logs or time.monotonic() >= deadline:
                return "".join(log.read_text() for log in logs)
            time.sleep(0.05)

    def test_turn_boundary_and_filters(self):
        records = [
            self.meta,
            user("previous window"),
            mark("other"),
            row("response_item", type="reasoning", text="private reasoning"),
            row("response_item", type="function_call_output", output="secret"),
            row(
                "response_item",
                type="message",
                role="developer",
                content=[{"type": "input_text", "text": "system setup"}],
            ),
            user("harness setup", "agents_md.instructions"),
            user("implement sorting"),
            row("event_msg", type="user_message", message="duplicate"),
            row(
                "response_item",
                type="message",
                role="assistant",
                phase="final_answer",
                content=[{"type": "output_text", "text": "sorting passed"}],
            ),
            mark("current"),
            user("future window"),
            mark("later"),
        ]
        self.path.write_bytes(b"".join(records))
        begin, end, _ = adapter.checkpoint(self.event, self.path.stat().st_size)
        self.assertEqual(
            adapter.segment(self.path, begin, end),
            "user: implement sorting\n\nassistant: sorting passed",
        )

    def test_snapshot_separates_same_turn_compactions(self):
        first = self.meta + user("one") + mark("current")
        self.path.write_bytes(first + user("two") + mark("current"))
        for size, expected in [(len(first), "one"), (self.path.stat().st_size, "two")]:
            begin, end, _ = adapter.checkpoint(self.event, size)
            self.assertEqual(
                adapter.segment(self.path, begin, end), "user: " + expected
            )

    def test_marker_flushed_after_hook_snapshot(self):
        first = self.meta + user("first") + mark("other") + user("second")
        self.path.write_bytes(first + mark("current") + mark("current"))
        start, end, _ = adapter.checkpoint(self.event, len(first) + 3)
        self.assertEqual(adapter.segment(self.path, start, end), "user: second")

    def test_byte_limit(self):
        records = [user(f"{n} " + "é" * 3_000 + f" end{n}") for n in range(60)]
        self.path.write_bytes(b"".join(records))
        text = adapter.segment(self.path, 0, self.path.stat().st_size)
        self.assertLessEqual(len(text.encode()), adapter.LIMIT)
        self.assertTrue(text.startswith("user: 0 "))
        self.assertTrue(text.endswith("end59"))
        self.assertIn("[... text omitted ...]", text)
        self.assertNotIn("end30", text)

    def test_missing_transcript(self):
        result = self.hook(dict(self.event, transcript_path=None), "--dry-run")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no transcript path", result.stderr)
        self.assertFalse(result.stdout)

    def test_detached_writer_logs_once_per_checkpoint(self):
        self.path.write_bytes(
            self.meta + mark("current", "1. Current Work:\nSorted the menu.")
        )
        for _ in range(2):
            result = self.hook(self.event)
            self.assertEqual(result.returncode, 0, result.stderr)
        log = self.entries(wait=5)
        time.sleep(0.5)
        log = self.entries()
        self.assertEqual(log.count("**Work**: Sorted the menu."), 1, log)
        self.assertIn(self.session[:8], log)
        self.assertEqual((self.temp / "codex/compact-log/errors.log").read_text(), "")

    def test_subagents_and_exec_sessions_are_skipped(self):
        native = mark("current", "1. Current Work:\nSorted the menu.")
        self.path.write_bytes(self.meta + native)
        self.assertEqual(
            self.hook(dict(self.event, agent_id=self.session)).returncode, 0
        )
        self.path.write_bytes(
            row("session_meta", id=self.session, source="exec") + native
        )
        self.assertEqual(self.hook(self.event).returncode, 0)
        time.sleep(1)
        self.assertEqual(self.entries(), "")
        self.assertFalse((self.temp / "codex/compact-log").exists())

    def test_fh_codex_summarizes_on_the_fh_claude_account(self):
        home = Path.home()
        self.assertNotIn("CLAUDE_CONFIG_DIR", adapter.claude_env())
        adapter.CODEX_HOME = home / ".codex-fh"
        self.addCleanup(setattr, adapter, "CODEX_HOME", home / ".codex")
        self.assertEqual(
            adapter.claude_env()["CLAUDE_CONFIG_DIR"], str(home / ".claude-fh")
        )

    def test_historical_segments(self):
        cases = [
            (
                "01a23ded-062d-7751-8555-738a474abca4",
                "01a25170-0fce-74c0-b04a-e981ad310879",
                "todoist",
                "AGENTS.md instructions",
            ),
            (
                "01a23757-9586-7271-85ef-662e3b0d63bf",
                "01a23c46-c057-7332-b7f8-5205ab065268",
                "Open the tmux session in a new pane",
                "If I upgrade to Pro, do I get access to better models?",
            ),
        ]
        for session, turn, include, exclude in cases:
            paths = list(SESSIONS.glob(f"*/*-{session}.jsonl"))
            if not paths:
                self.skipTest("the December 2026 rollouts are on the work laptop only")
            with self.subTest(session=session):
                event = dict(
                    self.event,
                    session_id=session,
                    turn_id=turn,
                    transcript_path=str(paths[0]),
                )
                start, end, native = adapter.checkpoint(event, paths[0].stat().st_size)
                segment = adapter.segment(paths[0], start, end)
                self.assertFalse(native)
                self.assertIn(include, segment)
                self.assertNotIn(exclude, segment)


if __name__ == "__main__":
    unittest.main()
