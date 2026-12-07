"""Check real Codex hook inputs against the shared policies in dotfiles."""

import base64
import json
import os
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CODEX = Path(__file__).resolve().parents[1]
CONFIG = json.loads((CODEX / "personal-hooks.json").read_text())
MATCHER = re.compile(CONFIG["hooks"]["PreToolUse"][0]["matcher"])


class PreToolUse(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        subprocess.run(["git", "init", "-q", str(self.cwd)], check=True)

    def check(self, name, args, error=""):
        self.assertRegex(name, MATCHER)
        result = subprocess.run(
            [sys.executable, "-B", str(CODEX / "hooks/pre-tool-use.py")],
            input=json.dumps(
                {"cwd": str(self.cwd), "tool_name": name, "tool_input": args}
            ),
            env={**os.environ, "HOME": str(self.cwd)},
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2 if error else 0, result.stderr)
        self.assertEqual(result.stdout, "")  # Leave the native approval decision alone.
        if error:
            self.assertIn(error, result.stderr)

    def patch(self, body, error=""):
        self.check(
            "apply_patch", {"command": f"*** Begin Patch\n{body}\n*** End Patch"}, error
        )

    def test_a_linter_crash_allows_the_call_but_a_block_still_stops_it(self):
        hook = runpy.run_path(str(CODEX / "hooks/pre-tool-use.py"))

        def crash(*args):
            raise RuntimeError("lint-outbound bug")

        def block(*args):
            raise hook["Block"]("guard")

        self.assertEqual(hook["fail_open"](crash)("Write", {}), [])
        with self.assertRaises(hook["Block"]):
            hook["fail_open"](block)("Write", {})

    def test_pairing_checks_both_ends_of_moves_and_each_file(self):
        (self.cwd / ".git/claude-pairing").touch()
        self.patch(
            "*** Update File: a\n@@\n-old\n+new\n*** Delete File: b", "while pairing"
        )
        self.patch("*** Update File: a\n@@\n-old\n+new")
        self.check("Bash", {"command": "git add ."}, "pairing guard")
        (self.cwd / ".git/claude-pairing").unlink()
        self.patch(
            "*** Update File: a\n*** Move to: .git/claude-pairing\n@@\n-old\n+new",
            "protects",
        )
        self.patch(
            "*** Update File: .git/claude-pairing\n*** Move to: b\n@@\n-old\n+new",
            "protects",
        )

    def test_markdown_in_second_file_of_patch(self):
        self.patch(
            "*** Add File: a.py\n+'“ok”'\n*** Add File: b.md\n+Say “hello”.", "quote"
        )

    def test_confirmed_shell_command_preserves_normal_approvals(self):
        self.check(
            "Bash", {"command": "git push --force origin main"}, "explicit approval"
        )
        self.check(
            "Bash", {"command": "# user-approved:\ngit push --force origin main"}
        )

    def test_gmail_mime_with_attachments(self):
        name = "mcp__codex_apps__gmail_send_email"
        original = {"mime_type": "text/plain", "body": {"content": "Say “hello”."}}
        self.check(name, {"subject": "Message", "payload": original}, "quote")
        text = base64.urlsafe_b64encode("Say “hello”.".encode()).decode().rstrip("=")
        encoded = {"mime_type": "text/plain", "body": {"base64_url_content": text}}
        self.check(
            name,
            {"payload": {"mime_type": "multipart/alternative", "parts": [encoded]}},
            "quote",
        )
        attachment = {
            **original,
            "content_disposition": "attachment",
            "filename": "quoted.txt",
        }
        self.check(
            name,
            {
                "subject": "Message",
                "payload": {"mime_type": "multipart/mixed", "parts": [attachment]},
            },
        )

    def test_shared_outbound_checks_for_direct_and_app_mcp_names(self):
        for name, args in (
            ("mcp__linear__save_issue", {"description": "A “quote”."}),
            (
                "mcp__notion__notion-update-page",
                {"properties": {"Title": "A “quote”."}},
            ),
            ("mcp__slack__slack_send_message", {"text": "A “quote”."}),
            ("mcp__codex_apps__slack_send_message", {"text": "A “quote”."}),
        ):
            with self.subTest(name=name):
                self.check(name, args, "quote")

    def test_github_comment_ignores_metadata(self):
        name = "mcp__codex_apps__github_add_review_to_pr"
        self.check(
            name,
            {
                "review": "Message.",
                "file_comments": [{"path": "“orig”", "body": "Ok."}],
            },
        )
        self.check(
            name, {"file_comments": [{"path": "orig", "body": "Say “hello”."}]}, "quote"
        )


if __name__ == "__main__":
    unittest.main()
