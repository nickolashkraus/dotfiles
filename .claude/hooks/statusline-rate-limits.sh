#!/usr/bin/env bash
# Claude Code status line command. Prints nothing; it saves the session's
# `rate_limits` to the config directory so the tmux Powerline `ai_usage`
# segment can show them. Claude Code passes `rate_limits` only to the status
# line command, so this is the one place they can be read without the OAuth
# token.
#
# The input omits `rate_limits` before the first API response, so the cache is
# written only when they are present and an earlier value is kept otherwise.

cache="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/rate-limits.json"
limits=$(jq -c '.rate_limits // empty' 2>/dev/null) || exit 0
[ -n "$limits" ] || exit 0
tmp="$cache.$$"
printf '{"updated_at":%s,"rate_limits":%s}\n' "$(date +%s)" "$limits" \
  >"$tmp" && mv "$tmp" "$cache"
