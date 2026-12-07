"""Apply the dotfiles shell, pairing and prose checks to Codex tool inputs."""

from __future__ import annotations

import base64
import json
import os
import re
import runpy
import subprocess
import sys
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[2] / ".claude/hooks"
PATCH_PATH = re.compile(r"^\*\*\* (Add File|Delete File|Update File|Move to): (.+)$")


class Block(Exception):
    pass


def check_shell(event):
    for check in ("confirm-risky", "model-policy", "pairing-guard"):
        result = subprocess.run(
            [sys.executable, str(HOOKS / f"{check}.py")],
            input=json.dumps(event),
            text=True,
            timeout=10,
            check=False,
        )
        if result.returncode:
            raise Block(f"The {check} hook stopped the command.")


def check_patch(patch, lint):
    # Prefer the grammar's explicit file headers. Added/deleted content always
    # starts with +/-, so a patch cannot hide a second file inside a hunk.
    lines = patch.strip().splitlines()
    if not lines or lines[0] != "*** Begin Patch" or lines[-1] != "*** End Patch":
        raise Block("Cannot read the apply_patch input to check the changed paths.")
    guard = runpy.run_path(str(HOOKS / "pairing-guard.py"))
    path = None
    operation = None
    added = []
    anchored = False

    def check_file():
        if path is None:
            return
        if guard["file_tool_blocks"](str(path), Path.cwd()):
            raise Block(f"The pairing guard protects {path}.")
        # Add and delete can overwrite or remove the user's work with no
        # expected old text. Only contextual updates are safe while pairing.
        if guard["paired_gitdir_for"](path) and (
            operation != "Update File" or not anchored
        ):
            raise Block(
                f"Use a contextual update for {path} while pairing, or ask the user to make the change."
            )
        violations = lint(
            "Edit", {"file_path": str(path), "new_string": "\n".join(added)}
        )
        if violations:
            raise Block("\n".join(violations))

    for line in lines[1:]:
        header = PATCH_PATH.match(line)
        if header:
            check_file()
            operation, name = header.groups()
            path = Path.cwd() / name
            added = []
            anchored = False
        elif line.startswith("+"):
            added.append(line[1:])
        elif line.startswith((" ", "-")) and line[1:].strip():
            anchored = True
    check_file()


def fail_open(function):
    """Allow the call when the shared linter crashes, as Claude's hook does.

    The shell guards and the pairing checks still fail closed.
    """

    def call(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Block:
            raise
        except Exception as exc:  # noqa: BLE001
            print(
                f"pre-tool-use: lint-outbound failed, text not checked: {exc!r}",
                file=sys.stderr,
            )
            return []

    return call


def unchecked(*args, **kwargs):
    return []


def load_linter():
    try:
        linter = runpy.run_path(str(HOOKS / "lint-outbound.py"))
    except Exception as exc:  # noqa: BLE001
        print(f"pre-tool-use: lint-outbound failed to load: {exc!r}", file=sys.stderr)
        linter = {}
    return (
        fail_open(linter.get("collect_violations", unchecked)),
        fail_open(linter.get("lint_text", unchecked)),
    )


def mail_prose(part):
    # An attachment may itself be text or a message/rfc822 with nested parts.
    if part.get("content_disposition") == "attachment" or part.get("filename"):
        return
    if part.get("mime_type", "").lower().startswith("text/"):
        body = part.get("body") or {}
        if isinstance(body.get("content"), str):
            yield body["content"]
        elif body.get("base64_url_content"):
            encoded = body["base64_url_content"]
            raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            yield raw.decode(part.get("charset") or "utf-8")
    for child in part.get("parts") or []:
        yield from mail_prose(child)


def main():
    event = json.load(sys.stdin)
    os.chdir(event["cwd"])
    name = event["tool_name"]
    args = event["tool_input"]
    if name == "Bash":
        if args.get("workdir"):
            os.chdir(args["workdir"])
            event["cwd"] = str(Path.cwd())
        check_shell(event)
    lint, lint_text = load_linter()
    if name == "apply_patch":
        check_patch(args["command"], lint)
        return

    violations = []
    if name.startswith("mcp__codex_apps__gmail_"):
        args = {
            "subject": args.get("subject"),
            "body": "\n".join(mail_prose(args.get("payload") or {})),
        }
        name = "mcp__claude_ai_Gmail__send_message"
    elif name.startswith("mcp__codex_apps__github_"):
        # The inputs include branch names, filenames and IDs, as well as prose.
        if name.endswith(("_create_pull_request", "_update_pull_request")) and args.get(
            "body"
        ):
            violations.extend(lint_text(args["body"], "body", is_pr_body=True))
            args = {key: value for key, value in args.items() if key != "body"}
        fields = ("title", "body", "review", "commit_message", "commit_title")
        prose = {key: args[key] for key in fields if key in args}
        prose["comments"] = [
            item["body"] for item in args.get("file_comments") or [] if item.get("body")
        ]
        args = prose
    violations.extend(lint(name, args))
    if violations:
        raise Block("Fix the outbound text and retry.\n" + "\n".join(violations))


if __name__ == "__main__":
    try:
        main()
    except (
        Block,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"Ditheistic pre-tool check: {exc}", file=sys.stderr)
        sys.exit(2)
