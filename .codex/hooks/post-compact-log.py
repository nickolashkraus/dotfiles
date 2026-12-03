#!/usr/bin/env python3
"""Adapt a Codex compaction event for the shared daily log writer."""

import json
import subprocess
import sys
from pathlib import Path


def recap(event):
    trigger = event.get("trigger", "unknown")
    fallback = f"Codex compacted the session ({trigger})."
    path = event.get("transcript_path")
    if not path:
        return fallback
    summary = None
    final = ""
    with Path(path).open() as transcript:
        for line in transcript:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            payload = record.get("payload", {})
            if record.get("type") == "compacted":
                summary = payload.get("message")
            elif record.get("type") == "event_msg" and payload.get("type") == "agent_message":
                if payload.get("phase") == "final_answer":
                    final = payload.get("message")
                    summary = None
    if summary:
        return summary
    return f"{fallback} Latest reply: {final}" if final else fallback


event = json.load(sys.stdin)
try:
    event["compact_summary"] = recap(event)
except OSError:
    event["compact_summary"] = "Codex compacted the session. Transcript unavailable."
writer = Path(__file__).resolve().parents[2] / ".claude/hooks/post-compact-log.sh"
subprocess.run([writer], input=json.dumps(event), text=True, check=True)
