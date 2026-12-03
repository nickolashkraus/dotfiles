---
name: pr
description: >
  Create a branch and pull request from the current commits. TRIGGER when: user
  has commits ready and wants a branch + push + PR. SKIP: still need to commit
  (use `commit`) or want the full pipeline (use `ship-pr`).
disable-model-invocation: false
allowed-tools: Bash, Read
argument-hint: "[--no-pulse] [--worktree] [linear-issue]"
---

You are creating a pull request. Follow every step in order.

Parse `$ARGUMENTS` for flags and a Linear issue slug:

- `--no-pulse`: Skip the local Pulse gate in Step 3 (the `fh-pulse` bot still
  reviews the PR after push).
- `--worktree`: Create a new worktree instead of switching branches.
- Anything else is treated as a Linear issue slug.

## Step 1: Determine the default branch

```
git remote show origin | grep 'HEAD branch' | awk '{print $NF}'
```

## Step 2: Understand the changes

Run `git log` and `git diff` against the default branch to understand all
commits that will be included in the pull request.

## Step 3: Pulse gate (Function-Health repos only)

If `--no-pulse` was passed, skip this step entirely and proceed to Step 4.

If the repo's `origin` is in the `Function-Health` org, run
`Skill(skill: "pulse-review")` before pushing and follow it as written: it runs
Pulse once, fixes the real bugs and does not re-run. Amend any fix it makes
into the commit it fixes (one commit per PR, per @~/.claude/rules/git.md)
before Step 4, which builds the branch from HEAD and, with `--worktree`,
discards uncommitted work. Note what it left for the PR so Step 5 can carry the
reasoning into the PR description.

Skip this step for non-Function-Health repos and for the pulse repo itself.

## Step 4: Create the branch and push

Before any push, run the repo's full local CI per "Pushing" in
@~/.claude/rules/git.md, and do not push until it passes. Skip this run only
when Step 3's `pulse-review` ran the full local CI after its last fix; when it
ran none (it opted out, or found nothing to fix), run it here.

If already on a non-default branch, push it. Otherwise:

1. Determine the branch name:
   - If a Linear issue was passed, use the lowercase slug plus a short
     hyphenated description of the work (e.g., `epd-1337-require-ssl`), not the
     bare slug. The description makes the branch identifiable at a glance.
   - Otherwise, derive a short descriptive name from the changes.
2. If `--worktree` was set, first stop unless `git status --porcelain` prints
   nothing, since step b discards uncommitted work. Then:
   a. Create a worktree at HEAD with the new branch:
      `git worktree add -b <branch> ../<branch> HEAD`, then run
      `worktree-links`
   b. Reset the default branch to match the remote:
      `git reset --hard origin/<default-branch>`
   c. Change to the worktree: `cd ../<branch>`
   All subsequent steps happen in the worktree.
3. Otherwise, create and check out the branch. If the commits were made on the
   default branch (e.g., `ship-pr` committed there before calling this skill),
   move the default branch back so the commits live only on the new branch:
   `git branch -f <default-branch> origin/<default-branch>`.
4. Push.

## Step 5: Create the pull request

Create the pull request using `gh pr create` against the default branch:

- If a Linear issue was provided, fetch the issue title from Linear and use it
  as the pull request title, prefixed with the issue slug (e.g., `EPD-1337: Add
  Input Validation`). Always prefer the Linear issue title over deriving one
  from the diff. When the PR only contributes to or relates to the issue
  (partial work, a follow-up, one half of a larger cleanup), keep a descriptive
  title that includes the slug instead; do not claim the issue title.
- Write the description following the pull request rules from
  @~/.claude/rules/git.md:
  - Scale the description with the complexity of the change.
  - Trivial: Single sentence or empty body.
  - Small to medium: Declarative summary, code snippets if helpful, `**NOTE**`
    blocks for secondary context.
  - Large: `## Overview`, then `## Implementation Details`,
    `## References` as needed. Never a `## Testing` section; tests are visible
    in the diff and in CI, so restating them is noise (see
    @~/.claude/rules/git.md).
- Do not add boilerplate sections the change does not warrant.
- If the description has a `## References` block with Linear issues (entries
  like `[BYB-NNNN](...)`), fetch each issue's verbatim title via
  `mcp__linear__get_issue` and use it after the colon. Never paraphrase or
  abbreviate the title; this matches the rule in @~/.claude/rules/git.md and
  avoids a manual round-trip with the user.
- For any non-trivial PR body, write the Markdown to `/tmp/pr-<N>-body.md` (or
  `/tmp/pr-new-body.md` before the number is known) and pass it via `gh pr
  create --body-file`. Do not inline the body via `--body "$(cat <<'EOF' ...
  EOF)"`; defensive escapes inside an inline heredoc tend to leak through as
  literal backticks and dollars.

Print the pull request URL when done.

## Step 6: Open a review window

Invoke `Skill(skill: "pr-window")` from the worktree. Every pull request gets a
tmux window on its own worktree, showing the diff, so edits can be made by hand
instead of through another round of instructions.

This is not optional and does not need to be offered first. Skip it only when
`$TMUX_PANE` is unset, which means there is no session to open a window in.

## Step 7: Fix CI

Invoke `Skill(skill: "fix-ci")` on the pull request and run it until every
check passes, per "Pushing" in @~/.claude/rules/git.md.
