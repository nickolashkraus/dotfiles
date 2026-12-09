"""Powerline segments for Claude and Codex subscription usage.

Both read files their own tools write. The Claude Code status line command
(`~/.claude/hooks/statusline-rate-limits.sh`) saves its `rate_limits`, and
Codex logs a `rate_limits` object in every `token_count` event of its session
files. A window whose reset time has passed is dropped, since its last reading
no longer applies.

Each segment is labeled with a Nerd Fonts codicon, so the terminal font has to
be a Nerd Font (MesloLGS Nerd Font Mono).
"""

import glob
import json
import os
import time
from datetime import date, timedelta

WARNING_PERCENT = 75
CRITICAL_PERCENT = 90
CODEX_REFRESH_SECONDS = 15
CODEX_LOOKBACK_DAYS = 8
CODEX_TAIL_BYTES = 256 * 1024
# Nerd Fonts codicons `cod-claude` and `cod-openai`. Codex has no icon of its
# own, so it uses the OpenAI logo.
CLAUDE_ICON = "\uec82"
OPENAI_ICON = "\uec81"

_codex = {"checked": 0.0, "windows": []}


def _window_label(minutes):
    if minutes % 1440 == 0:
        return f"{minutes // 1440}d"
    return f"{minutes // 60}h"


def _render(name, windows):
    now = time.time()
    live = [w for w in windows if w[2] > now]
    if not live:
        return None
    # The fullest window is the one that blocks first, so it alone is shown.
    _, worst, resets_at = max(live, key=lambda w: w[1])
    percent = f" {worst:.0f}%"
    if worst >= CRITICAL_PERCENT:
        fmt = "%H:%M" if resets_at - now < 86400 else "%a %H:%M"
        percent += time.strftime(" (" + fmt + ")", time.localtime(resets_at))
        group = "ai_usage_critical"
    elif worst >= WARNING_PERCENT:
        group = "ai_usage_warning"
    else:
        group = "ai_usage"
    # Powerline draws no divider between the parts of one segment.
    return [_part(name, "ai_usage"), _part(percent, group)]


def _part(contents, group):
    return {
        "contents": contents,
        "highlight_groups": [group, "ai_usage"],
        "divider_highlight_group": "ai_usage:divider",
    }


def claude(pl, config_dir="~/.claude", name=CLAUDE_ICON):
    """Return the fuller of one Claude Code account's usage windows."""
    path = os.path.join(os.path.expanduser(config_dir), "rate-limits.json")
    try:
        with open(path) as f:
            limits = json.load(f)["rate_limits"]
    except (OSError, ValueError, KeyError):
        return None
    windows = []
    for key, label in (("five_hour", "5h"), ("seven_day", "7d")):
        window = limits.get(key)
        if window:
            windows.append(
                (
                    label,
                    float(window["used_percentage"]),
                    float(window["resets_at"]),
                )
            )
    return _render(name, windows)


def _codex_sessions(root):
    today = date.today()
    paths = []
    for back in range(CODEX_LOOKBACK_DAYS):
        day = (today - timedelta(days=back)).strftime("%Y/%m/%d")
        paths.extend(glob.glob(os.path.join(root, day, "rollout-*.jsonl")))
    dated = []
    for path in paths:
        try:
            dated.append((os.path.getmtime(path), path))
        except OSError:
            pass
    return [path for _, path in sorted(dated, reverse=True)]


def _last_rate_limits(path):
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        f.seek(max(0, f.tell() - CODEX_TAIL_BYTES))
        tail = f.read()
    for line in reversed(tail.splitlines()):
        if b'"rate_limits"' not in line:
            continue
        try:
            limits = json.loads(line).get("payload", {}).get("rate_limits")
        except (ValueError, AttributeError):
            continue
        if limits:
            return limits
    return None


def _codex_windows(root):
    # A session can start before its first API response, so fall back to
    # older sessions until one has a reading.
    for path in _codex_sessions(root)[:5]:
        try:
            limits = _last_rate_limits(path)
        except OSError:
            continue
        if not limits:
            continue
        windows = []
        for key in ("primary", "secondary"):
            window = limits.get(key)
            if window and window.get("resets_at"):
                windows.append(
                    (
                        _window_label(int(window["window_minutes"])),
                        float(window["used_percent"]),
                        float(window["resets_at"]),
                    )
                )
        return windows
    return []


def codex(pl, sessions_dir="~/.codex/sessions", name=OPENAI_ICON):
    """Return the fullest Codex usage window from the newest session log."""
    now = time.time()
    if now - _codex["checked"] >= CODEX_REFRESH_SECONDS:
        _codex["windows"] = _codex_windows(os.path.expanduser(sessions_dir))
        _codex["checked"] = now
    return _render(name, _codex["windows"])
