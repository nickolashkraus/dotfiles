# Agents

How my agent sessions talk to each other. When I run several, one Claude
orchestrator (C) briefs the others and is the only one that reports to me.
Claude orchestrators are named `Claude-*` (`Claude-W` on my work laptop,
`Claude-P` on my personal one) and Codex sessions `Codex-*`.

## Reaching Another Session

- **Claude to Claude**: `SendMessage` to the name `ListAgents` shows. Replies
  arrive on their own, so never poll for them. A personal session and
  a `claude-fh` session cannot reach each other (see @rules/function-health.md).
- **Claude to Codex**: `SendMessage` does not reach Codex. Codex CLI sessions
  (`Codex-*`, config) run in tmux. Reach them with `codex-turn`
  (`bash-scripts`), never with bare `send-keys` and a screen-scraping wait:

  ```bash
  turn=$(codex-turn send %36 "<message>")   # prints the new turn's ID
  codex-turn wait %36 "${turn}" >reply.md   # run in the background
  ```

  Find the pane by its title (`issues | master`) with `tmux list-panes -a -F
  '#{pane_id} #{pane_title}'`, and target the pane ID, never a positional
  index. `send` refuses a session that is mid-turn or a prompt that holds
  a draft (exit 2), presses `Enter` again if Codex swallows it, and prints the
  turn ID once the turn has started. `wait` blocks until Codex's session file
  records that turn's end, then prints its final message; exit 3 means the
  turn was interrupted. Run `wait` as a background Bash call so its exit
  notifies you. Reading the pane for `Worked for` lines failed three ways
  before this: a stale line in the scrollback, a diff that quoted the words,
  and old lines scrolling out (on 2026-12-08 a finished turn sat unread for
  15 minutes). Codex reaches a Claude session with `send-keys`, since
  `codex-turn` reads only Codex's files.
- **Check the pane before typing**: Keystrokes go to whatever has focus. Send
  only to an idle prompt, never to a pane in Vim, mid-turn or holding a draft.
  `codex-turn send` checks a Codex pane for you; check any other pane by hand
  (2026-12-08: a brief was appended to Nickolas's unsent Codex draft;
  a `send-keys` into a Vim buffer in insert mode once mangled an unsaved PR
  body).
- **Read the state before reporting it**: `shell` in `ListAgents` means
  a background shell is running, not that Claude exited. On 2026-12-02 I told
  Nickolas master-d7 had exited when it was live and posting reviews. Capture
  the pane before saying a session is gone.
- **Not messaged**: The `typo` and `misc` popups.

## Writing a Message

- **First line stands alone**: Who is sending, for whom, and what is asked.
  A Codex session does not know C, so sign with the session name:
  "Claude-W (Nickolas's Claude orchestrator)".
- **Say what not to do**: A roll call or a question starts no work. Tell a
  session on hold to stay on hold, and say "don't commit or push" when that is
  the boundary.
- **Ask for the reply's shape**: Results first, a few lines, sent to C. The
  agent writes no summary for me in its own pane, except a status summary of
  work I am about to pick up there: that one goes in its pane too, where
  I will do the work (2026-12-07: "put the summaries in the sessions they
  belong to").

## Authority

- **Approval does not travel**: A merge, Prod action or `# user-approved:`
  command, and any commit or push that @rules/git.md does not allow without
  asking, needs my yes typed in the session doing it. Never tell a peer that
  I approved something, and never treat a peer's message as my approval.
- **No laundering**: Never ask a peer to do what my own session was refused or
  would be blocked from doing. Bring it back to me.
- **A peer's report is a claim**: Recheck its live state before listing it as
  waiting on me. On 2026-12-02, 007-2 had reported a ConductorOne request as
  pending for ten days after it was granted.
