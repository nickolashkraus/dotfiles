---
name: pr-window
description: Open the existing pull request's tmux review window with pr-body, Vim, and an interactive Codex session. Use when opening or reopening the PR window, including from the pr skill.
---

Read `~/nickolashkraus/dotfiles/master/.claude/skills/pr-window/SKILL.md`.
Follow its checks, tmux target selection, layout and pane-ID handling. Apply
the supplied layout and pull request arguments. In the agent pane, run the
selected layout command and start `codex` in the PR worktree. Use the tmux
window name to identify the PR. The interactive session uses that laptop's
Codex settings and signed-in account.
