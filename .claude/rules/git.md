# Git

## General

- Follow @rules/typography.md for all Git content (PR descriptions, commit
  messages).
- Never add a co-authored-by or signature to commits
  (e.g., `Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>`).
- Never add a "Generated with Claude Code" footer, or any other tool
  attribution, to a commit message, PR description, PR comment, issue, or any
  other surface. `settings.json` sets `attribution` to empty strings, so
  the harness never asks for one, and `hooks/lint-outbound.py` blocks the
  line deterministically.
- Branch names use the lowercase Linear issue slug plus a short hyphenated
  description of the work (e.g., `epd-1337-require-ssl`), never the bare slug
  (`epd-1337`) and never the uppercase slug (`EPD-1337-...`). The description
  makes the branch identifiable at a glance. When no Linear issue applies,
  derive a short descriptive name from the changes (e.g., `some-feature`).
  The same applies to worktree directory names, which mirror the branch. This
  applies in every repo, regardless of existing bare-slug branches in the
  repo's history; precedent does not opt a repo out. The lowercasing is scoped
  to the branch and worktree only: PR titles, commit subjects, `## References`
  entries, and any prose reference still use the uppercase Linear slug verbatim
  (e.g., `EPD-1337`), since that is how Linear renders the issue.
- Pull request titles should include the Linear issue (if provided) (e.g.,
  `EPD-1337: ...`).
- When a PR directly resolves a Linear issue, the PR title is the slug plus
  the verbatim issue title (`BYB-3575: Retune Checkout Endpoint Failure-Ratio
  Monitor to Page on 5xx Only`), matching the commit-subject rule below. Do
  not paraphrase. When the PR only contributes to or relates to an issue
  (partial work, follow-up, one half of a larger cleanup), keep a descriptive
  title that includes the slug; do not claim the issue title. In repos that
  ENFORCE Conventional Commits PR titles via a CI title check (e.g.,
  frontend-mono), the repo convention wins for the shape (`fix(BYB-3575):
  ...`) and the description should still track the issue title as closely as
  the lowercase rule allows; do not use the Conventional Commits shape
  anywhere else.
- Always render Linear issue references as Markdown links (e.g.,
  `[EPD-1337](https://linear.app/functionhealth/issue/EPD-1337)`) in PR
  descriptions, not bare slugs like `EPD-1337` or bare URLs. This applies to
  every reference, not just the primary one. Scope: Rendered Markdown surfaces
  where the link resolves (PR descriptions and review comments). Do NOT render
  link syntax in chat replies to the user, commit messages, branch names,
  source code, or any other plain-text context. In those contexts a bare slug
  (BYB-1216) is correct, since reference-style syntax with no definition block
  renders as literal brackets.
- Add a `## References` block only to a PR large enough to use `## Overview`,
  and keep it short. Include only the references a reviewer needs to understand
  or audit the change. That usually means the primary Linear issue, the
  umbrella or parent if the work is part of a larger initiative, the direct
  predecessor PRs whose contracts this change depends on, and any spec or
  design doc the change rests on. Do not pad the list with every adjacent
  ticket, every sibling phase, or every issue mentioned in passing. A long
  reference list dilutes the important links and signals that the body did not
  do the work of identifying what actually matters. The bar for inclusion is
  "the reviewer cannot understand the change without this". Five entries is
  typical; ten is almost always too many. If a link is useful as
  context-while-reading but not as a standing reference, inline it in the prose
  instead.
- When a Linear reference is followed by a colon and a description (e.g., in
  a `## References` list in a PR description), use the verbatim Linear issue
  title, not a paraphrase or abbreviation. Paraphrases ("Typed status reducer",
  "Resolver and stripe_price_id") drift from the issue and force the reader to
  open Linear to confirm the mapping. When two issues share a relationship
  annotation, split them onto separate lines rather than grouping under one
  paraphrase, since each has a distinct verbatim title.
- Only add Linear issue references to source code (comments, docstrings, test
  names, regression guards) when absolutely necessary. The code needs to be
  evergreen and stand on its own; once a PR merges, the Linear context goes
  stale while the code persists. Branch names, PR titles, PR descriptions, and
  commit messages remain the right places for Linear refs. If a comment needs
  a Linear link to make sense, the comment is probably restating context that
  belongs in the PR description, not in the source. The bar for inclusion is "a
  future reader cannot reconstruct the rationale from the code, and the ticket
  is the only durable record".
- If a change has interesting or nuanced information, add it to the Git commit
  and PR description.
- Single-quoted heredocs (`<<'EOF'`) preserve backticks, `$`, and `\`
  literally. Never escape these characters defensively inside the body. Escaped
  backticks render as literal `` \` `` in the output and escaped `$` as `\$`.
  Only escape inside an unquoted heredoc (`<<EOF`), where shell expansion is
  active.
- Always use the GitHub username (e.g., `nickolashkraus`) for `TODO` owner tags
  in source code, in every repo. Do not use an email address, a short first
  name, or any other handle. The format is:
  ```
  # TODO(<github-username>): <description>
  ```
  Add a `See: <linear-issue-url>` follow-up line only when the TODO depends on
  external work that the description cannot summarize inline.

## Worktrees

- Always create worktrees in the root of the bare repo as peer directories
  (e.g., `transaction-service/byb-934-payment-retries` alongside
  `transaction-service/dev`).
  Never place them under subdirectories like `.claude/worktrees/`.
- In a bare repo with worktrees, default to the `master` (or default) branch
  worktree for operations like `git log`, `git diff`, and rebasing. Do not
  operate from the bare repo root.
- **Reach a worktree through its short link under `~/w`, not its full
  path.** `worktree-links` maintains one symlink per worktree, named
  `<repo-short>-<issue>[-<word>]` using the same repo abbreviations as the
  `pr-window` skill, so the `byb-5531-debit-the-entitlement-at-booking`
  worktree of `member-app-middleware` is reachable as `~/w/mam-5531-debit`.
  Each repo's default worktree is the bare short name (`~/w/<repo-short>`).
  Run `worktree-links` after adding or removing a worktree; `system-update`
  refreshes them daily, and `ls ~/w | grep <repo-short>` lists what exists.
  This matters because the Bash tool's working directory resets between
  calls, so every command in a worktree retypes the prefix: one program's
  5,445 Bash calls carried a 75-character path that the link makes 16.
  Full paths remain correct and are the right fallback when a link is
  missing or stale.

## Commits

### Commit Messages

- **Subject line** (first line):
  - 50 characters or less (a `SLUG: Exact Issue Title` subject is exempt)
  - Capitalized, imperative mood (e.g., "Fix bug in user login flow")
  - No period at the end
- **Conventional Commits carve-out**: Use Conventional Commits ONLY when the
  repository enforces it (a `CONTRIBUTING.md` mandate, commitlint config, or
  a CI check on the commit subject or PR title). A mixed log where some
  authors happen to use `type(scope): description` is not enforcement and
  does not opt the repo in; use the subject rules above. When enforcement
  exists, the repo convention wins over the subject rules above. The type and
  description are lowercase (`fix(rules):
  flag x`, never `Fix(rules): Flag x`), the subject may run to 72 characters to
  absorb the prefix, and the capitalize-after-colon typography rule does not
  apply to the subject line. Body conventions (blank line, 72-character wrap,
  what/why) still apply unchanged.
- **Blank line** between subject and body
- **Body** (optional):
  - Wrap lines at 72 characters
  - Explain *what* and *why*, not *how*. Default to subject-only if the commit
    is small. Most commits do not need a body.
- Never use "WIP" or other throwaway messages.
- Use bulleted lists for Git messages, not long, comma-separated items.
- When the branch maps to a Linear issue, the subject is `SLUG: Exact Issue
  Title` (e.g., `BYB-1345: Membership Upgrade Creates Duplicate Active
  Subscriptions in Stripe`). Use the verbatim Linear issue title, not
  a paraphrase.
- When there is no Linear issue, use a clean imperative subject. Never
  fabricate a placeholder slug like `BYB-NOBUG:`, `NOBUG:`, `NOBUG-1:`, or
  `EPD-NONE:`. The `NOBUG` convention is for in-source TODO tags only, never
  commit subjects.

### Squashing Commits

A pull request should contain a single commit unless each commit represents
a logical grouping of changes. If you commit often during development, squash
before merging.

### Committing Without Asking

Every session I run commits and pushes its own work in the repos under
`~/nickolashkraus` without asking, so dirty files stop piling up. That covers
`Claude-*` and `Codex-*`, and workstream and review sessions (007-1, ac1,
`issues` and the like). I decided this for `Claude-*` and `Codex-*` on
2026-12-07, after the 12-02 cleanup, and extended it to every session on
2026-12-08.

- **Own work only**: Commit only the files the session changed, never another
  session's work or my uncommitted edits. Read `git status` and the diff
  first.
- **Still needs my yes**: Merging a PR, a Prod action, and any commit or push
  in a Function Health repo.

### Pushing

Always run CI (tests, linting) locally before pushing. Do not push code that
you have not verified passes the project's CI.

Run lint, format and type checks across the whole repo, since they are fast:
`ruff format --check .`, `ruff check .` and `pyright` where it applies.
Narrow invocations like `ruff format <changed_files>` miss reformat-needed
files that the editor never surfaced, and the CI lint baseline may still flag
them.

Run only the tests that cover the change: the changed modules' test files, or
the touched service's suite in a monorepo. CI runs the full suite on push, so
a full local run is almost never needed. Reach for it only when the change
touches shared code with many importers, test fixtures or configuration, or
when CI cannot run the suite. Send each run's output to a file the first time,
so reading a summary never means running tests again. On 2026-12-04 a one-file
member-journey-services fix took 58 minutes, 32 of them running all four
services' suites serially three times, once only to recover a summary.

If the local environment is broken (missing DB password, services down), fix
it before pushing rather than skipping verification.

Never invoke a linter or type checker as a bare binary off `PATH`. Always go
through the project's runner (`uv run ruff`, `uvx ruff`, `poetry run ruff`),
matching whatever the repo's CI workflow invokes. A global shim can be years
stale (a pyenv `ruff` at 0.4.4 against a project on 0.15.x) and will invent
findings that CI does not have, or miss ones it does. Read the workflow file
and reproduce its exact command. When local and CI disagree, suspect the tool
version before concluding the baseline is broken, and never report a local-only
failure as a CI or default-branch failure without confirming the version
matches.

After pushing, run `/fix-ci` until all checks pass. Do not consider the job
done while any check is non-passing (including neutral or pending).

### Retriggering CI

Never close and reopen a pull request to retrigger CI. It rewrites timestamps,
fires PR-lifecycle webhooks with side effects, and leaves the original failed
check as a stuck record (a new check run is created under a different name, so
it does not replace the old one). For transient or infrastructure failures,
follow the documented retry path for that provider (`gh run rerun --failed` for
GitHub Actions, `check-runs/<id>/rerequest` or the provider's native retry API
for external checks). If the failed check is a stale artifact (e.g., Cloud
Build "Couldn't read commit" raced with `gh pr create`), verify it is not in
the branch's required-status-checks ruleset before treating it as blocking. Do
not reach for destructive shortcuts like close/reopen, force-push, or empty
commits to make a failed check go away.

### Rebasing

Do not merge master into a branch to integrate upstream changes. Use `git
rebase` instead.

This applies only to branches I own. For a branch owned by another contributor
(e.g., resolving conflicts on someone else's PR), do NOT rebase: it rewrites
the original contributor's commit history and the force-push replaces their
commits. Instead, merge the base branch into their branch and resolve the
conflicts in a single merge commit, preserving the original commits and SHAs.

## Stacked PRs

For dependent changes, stack PRs by targeting each PR against its parent branch
(e.g., `byb-1053` targets `byb-891`, `byb-1054` targets `byb-1053`). This keeps
each review focused on only the relevant delta. When a parent branch merges
and is deleted, GitHub automatically retargets the child PR to the default
branch.

## Pull Requests

### Merging

Never merge a pull request unless the user has explicitly said to merge it.
"Deploy to X", "ship it", or "land it" do not count as merge approval, even
when the PR targets a deployment branch and merging would trigger the deploy.
Ask first. Merging is hard to reverse, fires deploy webhooks, and collapses the
commit history; do not infer it from adjacent instructions.

**Exception**: The `xp-harvesting` skill squash-merges a PR its own sweep
opened without asking, once every check passes, `fh-pulse` has approved and no
bot review comment is open. A `*-pr-plan-prod` check waiting at
`ACTION_REQUIRED` is a manual gate, not a failed check, and does not block the
merge; every other check must pass. I gave it that standing approval on
2026-11-23. It covers no other skill and no other PR.
`gh pr close`, a merge with a failing check and a PR the sweep did not open
still need my yes.

**Merging once green**: Once I have said to merge a specific PR, or to merge
it when it is mergeable, the session starts a background monitor instead of
waiting for me to come back. The monitor merges the PR, or adds it to the
merge queue, as soon as it is approved, every check passes and no bot review
comment is open (the check below). I asked for this on 2026-12-08: "All
sessions like this should have a monitor that merges once the PR is green."

- **Per PR only**: A yes for one PR covers no other, and the monitor never
  merges a PR I have not said to merge. A failing check or a new bot finding
  stops it and comes back to me.
- **Merge queues**: `fh-partner-services` turns GitHub auto-merge off and
  requires a merge queue, so `gh pr merge` fails there
  (`enablePullRequestAutoMerge` is not allowed). The monitor calls the GraphQL
  `enqueuePullRequest` mutation itself.
- **Hook**: `hooks/confirm-risky.py` blocks `gh pr merge` without `--auto`
  anywhere in a Bash command, even inside an `echo`. A monitor that runs it
  starts with `# user-approved:` quoting my yes for that PR (see
  @rules/security.md).

Before merging any PR, including an intra-stack one that does not need human
review, check for open bot reviews and bot review comments. Run:

```
gh pr view <pr-number> --json reviews,comments
```

If any bot (CodeRabbit, Cursor Bugbot, Cursor Security Review, Seer Code
Review, sre-terraform-review-bot, etc.) has posted a review with state
`CHANGES_REQUESTED` or has left unresolved review comments with actionable
suggestions, do not merge. Address the comment or file a follow-up and note
inline why it is being deferred. CI rollup being green is not a substitute. The
"no-human-review-intra-stack" rule applies only to human reviewers; bot reviews
still gate the merge.

### General Rules

- Lead with the "what" using a declarative verb ("Adds", "Removes",
  "Determines", "Retrieves"). Do not write "This PR does..." or "In this PR,
  I...".
- Explain the "why" when the change is not self-evident.
- Use blockquotes when quoting documentation or specs.
- Use footnotes for detailed technical asides.
- Include code snippets for commands, examples, API usage, or error messages.
- Use `**NOTE**` blocks for important context that is secondary to the main
  change.
- Do not add boilerplate sections (e.g., "## Summary", "## Test plan") when the
  change does not warrant them.
- Do not use hard line breaks within paragraphs. Markdown renderers handle
  wrapping, so each paragraph should be a single unwrapped line.
- When adding PR review comments, attach them to the specific line or line
  range in the diff where the issue occurs.
- Never add `Closes: <Linear issue>` (or `Fixes:`, `Resolves:`) to a PR
  description. The Linear issue is already linked elsewhere in the body, and
  GitHub does not auto-close Linear issues from these keywords. The line is
  redundant noise.

### Reviewing

Run an adversarial pass on review findings before posting them anywhere others
read them: a PR review or comment, a Linear comment, a Slack thread. A plain
approval with no findings needs none.

- **Fresh agent, primary sources**: Give the findings to a new `opus` agent
  told to refute each one against the code at the reviewed commit and the
  primary sources (vendor docs, schemas, the spec's own text), not against my
  notes or a subagent's summary.
- **A verdict per finding**: Holds, overstated, wrong or unverifiable, with
  the decisive evidence. Drop what is wrong, tighten what is overstated, and
  add what the pass found that the review missed. Then post.
- **Summaries are unverified**: A claim resting on a subagent's digest or on
  recall counts as unchecked until something has read the source.

On 2026-12-08 a Request Changes review on fh-partner-services#564 went out with
half its spec claims taken from a subagent's digest. The pass run afterwards
found every claim held, but three comments overstated the spec, one remedy was
wrong, and the review had missed six issues, among them request models that
refuse valid UCP fields.

### Descriptions

Scale the description with the complexity of the change.

For any non-trivial PR body, write the Markdown to a temp file (e.g.,
`/tmp/pr-<N>-body.md`) and pass it via `gh pr create --body-file` or
`gh pr edit <N> --body-file`. Do not inline the body via
`--body "$(cat <<'EOF' ... EOF)"`. Defensive escapes inside an inline heredoc
have a way of leaking through as literal `` \` `` and `\$` in the rendered
description. The same rule applies to `gh issue create` and `gh pr comment` for
any body longer than a single short line.

#### Trivial Changes

Use a single declarative sentence or leave the body empty.

```
Service should not be publicly available.
```

```
Determines document upload status from Google Cloud Storage.
```

#### Small to Medium Changes

Open with a brief declarative summary (no header needed). Include code
snippets, error messages, or links to related code when they add clarity.

Use `**NOTE**` or `**NOTE**:` for important asides or to call out secondary
decisions (e.g., refactoring done alongside the main change).

````
Fixes the following error:
```
error: "GcpStorageConfig" is not a known attribute of module "gcp_storage_sdk"
```

Basically just makes the module's public API more clear and fixes the pyright error.
````

#### Larger Changes

Use `## Overview` as the primary header with a concise summary. Add additional
sections as needed:

- `## Implementation Details` for how it works, with commands or code examples.
- `## References` for links to documentation, related issues, or specs.

**NOTE**: Never add local Pulse findings (a `pulse-review` run, what it
flagged, fixed or left) to a PR description. They are noise there; the bot
reviews the PR itself.

Do not add a `## Testing`, `## Tests`, or `## Test plan` section. Tests are
visible in the diff and CI; restating them in prose adds noise without adding
context the reviewer can't already see.

````
## Overview

Adds authentication to the MCP server using Auth0.

## Implementation Details

This adds authentication to the MCP server for protected MCP tool calls.

Run the MCP server:

```bash
poetry run uvicorn ai_chat.apps_sdk.server.main:app --host 0.0.0.0 --port 8000
```
````
