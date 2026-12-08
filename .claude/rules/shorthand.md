# Shorthand

How I talk to my agents. Every `Claude-*` and `Codex-*` session reads these
terms the same way. Codex-W did not have this list on 2026-12-08 and turned
three short instructions into three wrong actions: it answered in chat what
belonged in the daily notes, then rewrote links in a file when I asked for
full paths in its reply.

## Where Things Go

Unless a message names a project, "notes" and "tasks" mean the agent-os
checkout, `~/nickolashkraus/agent-os/master`.

- **Daily notes, today's notes, the notes**:
  `notes/daily/YYYY/MM/YYYY-MM-DD.md`, today's date from `date +%Y-%m-%d`.
- **Local notes**: Files in agent-os, never Notion, Linear or Slack. For
  a project, its `notes/YYYY-MM-DD.0X.md` (layout in agent-os
  `.claude/rules/projects.md`).
- **The log**: `notes/logs/YYYY/MM/YYYY-MM-DD.md`, the sessions' compact
  summaries.
- **Task file, today's tasks**: `tasks/daily/YYYY/MM/YYYY-MM-DD.md`.
- **Open items**: `tasks/open.md`.
- **Backlog**: `tasks/backlog.md`, or the project's `tasks/backlog.md`.
- **"Make a list" or "write up"**: Write it to the file the context points
  at, usually today's daily notes, then report the file. Chat alone is not
  the destination.

## Output

- **Full paths**: Every file named in a reply is its full absolute path
  (`/Users/nickolas/nickolashkraus/agent-os/master/notes/daily/2026/12/2026-12-08.md`),
  never "today's daily notes" or a repo-relative path. "Use full paths" is
  about the reply, not about rewriting the file's contents.
- **PRs**: The full link (`https://github.com/<owner>/<repo>/pull/<n>`).
- **Times**: With a zone (`12:56 CST`).
- **Length**: Results first, six lines or fewer (`general.md`).

## Replies

- **Post**: Publish the draft or review that was just shown. Nothing else.
- **Go, yes, do it**: Approves the step just proposed, and only that step.
- **OK**: Acknowledges. A bare OK is not approval of a pending yes-or-no.
- **A question** ("What is this?", "Is this right?"): Wants an answer, not
  a change or a commit.
- **"Deferring X", "not now"**: My own plan. Change nothing in Linear.
- **"This seems off"**: Recheck the last claim against the sources before
  saying anything else.
- **"Ship it", "deploy"**: Never a merge approval (`git.md`).

## Sessions

- **C**: `Claude-W`, the Claude orchestrator on the work laptop and the only
  session that reports to me. `Claude-P` is its peer on the personal laptop.
- **Codex-W**: The Codex session on the work laptop. Its earlier name was G.
- **mts**: The session that owns the inbox monitor and its watchdog. `inbox`
  is the monitor itself.
- **007-1, 007-2**: Project 007 workstream sessions. `ac1` and
  `agent-commerce-2` work on the agent-commerce learning repo.

## Repos

| Short   | Repo                      |
| ------- | ------------------------- |
| `ts`    | `transaction-service`     |
| `ppp`   | `ppp-service`             |
| `ms`    | `membership-service`      |
| `mam`   | `member-app-middleware`   |
| `mjs`   | `member-journey-services` |
| `fps`   | `fh-partner-services`     |
| `ent`   | `enterprise-service`      |
| `sre`   | `sre-infra-terraform`     |
| `admin` | `admin-app-fe-next`       |
| `fe`    | `frontend-mono`           |

`fps#563` is PR 563 in that repo. Another repo's short name is the initials
of its hyphenated segments. TS, PPP and MAM in prose mean the services.

## Terms

- **FH**: Function Health. **Dev, Staging, Prod**: Its environments.
- **PPP**: Pricing, Packaging, Payments (`ppp-service`).
- **BYBO**: My pillar. **MEE**: Member Experience Engineering.
- **Project 007**: Agent commerce with Muse and other personal agents.
- **PAP**: Personal Agent Protocol (`poppy.json`, Sessions, Direct Sign-In).
- **UCP**: Universal Commerce Protocol, the agent checkout API.
- **PRM**: OAuth protected resource metadata. **CIMD**: Client ID Metadata
  Document.
- **C1**: ConductorOne, where access is requested (`cone`).
- **DevHub, EasyDeploy**: The deploy tool for EasyDeploy services.
- **Pulse**: The `fh-pulse` review bot.
- **Linear slugs**: `NAV-` (Project 007), `BYB-` (my team), `CART-`,
  `MEMB-`, `SCH-`, `ECO-`, `EPD-`. `CREDIT-NN` is a PRD ID, not a Linear
  issue.
