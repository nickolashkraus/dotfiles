#!/usr/bin/env bash
# Claude Code status marker for tmux. Stores per-pane state and rolls up to
# a window-level @claude_status marker (highest-priority across panes).
#
# Usage:
#   tmux-status.sh working
#   tmux-status.sh input       # reads JSON payload from stdin; filters
#   tmux-status.sh idle
#   tmux-status.sh clear       # remove this pane's state (SessionEnd)
#   tmux-status.sh rollup ID   # recompute window marker for window-id ID
#                              # (used by tmux pane-exited hook)
#
# Pane state lives in pane option @claude_pane_status; tmux auto-clears it
# when the pane is destroyed. Window state lives in @claude_status; the
# Powerline format prepends it to the window status.
#
# Codex runs these hooks too. Its shared app-server runs them, outside any
# pane, so TMUX_PANE is unset there and the pane is found from the payload's
# session_id instead (see codex_pane).

if [ -n "${CLAUDE_TMUX_DEBUG:-}" ]; then
  log=/tmp/claude-tmux-debug.log
else
  log=/dev/null
fi
state="${1:-idle}"
echo "[$(date +%T)] state=$state TMUX_PANE=${TMUX_PANE:-unset}" >>"$log"

priorities=(input working idle)

rollup() {
  local win="$1"
  [ -z "$win" ] && return 0
  local rolled=""
  local prio p s
  for prio in "${priorities[@]}"; do
    while IFS= read -r p; do
      s=$(tmux show-options -pqv -t "$p" @claude_pane_status 2>/dev/null)
      if [ "$s" = "$prio" ]; then
        rolled="$prio"
        break 2
      fi
    done < <(tmux list-panes -t "$win" -F '#{pane_id}' 2>/dev/null)
  done

  local symbol=""
  case "$rolled" in
    working) symbol='⋯' ;;
    input) symbol='!' ;;
    idle) symbol='✓' ;;
  esac

  if [ -n "$symbol" ]; then
    tmux set-option -w -t "$win" @claude_status "$symbol" 2>>"$log"
  else
    tmux set-option -wu -t "$win" @claude_status 2>/dev/null
  fi
  echo "  -> rollup win=$win rolled=${rolled:-none}" >>"$log"
}

# Find the pane of a Codex thread the way `codex-turn` does: the thread's name
# is the first field of the pane title, after a spinner glyph mid-turn
# (`⠇ issues | master`). Prints nothing unless exactly one pane matches.
codex_pane() {
  local id name p cmd title first matches=()
  id=$(printf '%s' "$1" | jq -r '.session_id // empty' 2>/dev/null)
  [ -z "$id" ] && return 0
  name=$(jq -r --arg id "$id" 'select(.id == $id) | .thread_name // empty' \
    "${CODEX_HOME:-$HOME/.codex}/session_index.jsonl" 2>/dev/null | tail -n 1)
  [ -z "$name" ] && return 0
  while IFS=$'\t' read -r p cmd title; do
    [ "$cmd" = codex ] || continue
    title=${title%% | *}
    first=${title%% *}
    if [ "$first" != "$title" ] && ! [[ $first =~ [[:alnum:]] ]]; then
      title=${title#* }
    fi
    [ "$title" = "$name" ] && matches+=("$p")
  done < <(tmux list-panes -a -F '#{pane_id}	#{pane_current_command}	#{pane_title}' 2>/dev/null)
  [ "${#matches[@]}" -eq 1 ] && echo "${matches[0]}"
}

if [ "$state" = "rollup" ]; then
  rollup "$2"
  exit 0
fi

payload=""
[ -t 0 ] || payload=$(cat 2>/dev/null || true)

if [ -n "${TMUX_PANE:-}" ]; then
  pane="$TMUX_PANE"
elif [ -n "$TMUX" ]; then
  pane=$(tmux display-message -p '#{pane_id}' 2>/dev/null)
else
  pane=$(codex_pane "$payload")
fi
[ -z "$pane" ] && {
  echo "  -> no pane, exit" >>"$log"
  exit 0
}
win=$(tmux display-message -p -t "$pane" '#{window_id}' 2>>"$log")
[ -z "$pane" ] || [ -z "$win" ] && {
  echo "  -> no pane/win, exit" >>"$log"
  exit 0
}

case "$state" in
  clear)
    tmux set-option -pu -t "$pane" @claude_pane_status 2>/dev/null
    ;;
  input)
    # Notification hook fires for both permission requests and idle-timeout
    # "waiting for input" messages. Only treat permission-style messages as
    # needing attention; the idle case is already covered by Stop -> idle.
    if [ -n "$payload" ] && ! echo "$payload" | grep -qiE 'permission|approval|needs? (your )?(permission|approval|input)'; then
      echo "  -> input filtered (no permission keyword)" >>"$log"
      rollup "$win"
      exit 0
    fi
    tmux set-option -p -t "$pane" @claude_pane_status input 2>>"$log"
    ;;
  working | idle)
    tmux set-option -p -t "$pane" @claude_pane_status "$state" 2>>"$log"
    ;;
  *)
    echo "  -> unknown state, exit" >>"$log"
    exit 0
    ;;
esac

rollup "$win"
echo "  -> applied pane=$pane state=$state" >>"$log"
