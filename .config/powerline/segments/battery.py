"""Powerline segment for the Mac's battery charge, read from `pmset -g batt`.

It matches the Claude and Codex usage segments: a muted icon, then the
percentage, which turns yellow and then red as the charge runs low on battery
power.
"""

import re
import subprocess
import time

WARNING_PERCENT = 20
CRITICAL_PERCENT = 10
REFRESH_SECONDS = 10
BATTERY_ICON = "\N{BATTERY}"
AC_ICON = "\N{HIGH VOLTAGE SIGN}"

_PERCENT = re.compile(r"(\d+)%;")
_REMAINING = re.compile(r"(\d+:\d+) remaining")

_cache = {"checked": 0.0, "status": None}


def _read_status():
    try:
        out = subprocess.run(
            ["pmset", "-g", "batt"],
            capture_output=True,
            text=True,
            timeout=2,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    percent = _PERCENT.search(out)
    if not percent:
        return None
    remaining = _REMAINING.search(out)
    return (
        int(percent.group(1)),
        "'AC Power'" in out,
        remaining.group(1) if remaining else None,
    )


def _part(contents, group):
    return {
        "contents": contents,
        "highlight_groups": [group, "battery_status"],
        "divider_highlight_group": "battery_status:divider",
    }


def battery(pl):
    """Return the battery charge, or nothing on a Mac without a battery.

    The icon shows whether the Mac is on battery or AC power. On battery, the
    time remaining is added once the charge is critical.
    """
    now = time.time()
    if now - _cache["checked"] >= REFRESH_SECONDS:
        _cache["status"] = _read_status()
        _cache["checked"] = now
    if not _cache["status"]:
        return None
    percent, on_ac, remaining = _cache["status"]
    value = f" {percent}%"
    group = "battery_status"
    if not on_ac and percent <= CRITICAL_PERCENT:
        group = "battery_status_critical"
        if remaining:
            value += f" ({remaining})"
    elif not on_ac and percent <= WARNING_PERCENT:
        group = "battery_status_warning"
    icon = AC_ICON if on_ac else BATTERY_ICON
    return [_part(icon, "battery_status"), _part(value, group)]
