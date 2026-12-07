#!/usr/bin/env bash
#
# DESCRIPTION
#   Append a concise compact summary to a daily log file.
#   Reads session metadata and compact_summary from stdin JSON, extracts the
#   intent, work, findings and pending sections under whatever headings the
#   summary uses, and writes a short entry. Subagent and headless compactions
#   are skipped. Codex sessions reach it through .codex/hooks.
#
# USAGE
#   post-compact-log.sh
#
# STDIN
#   JSON with session_id, cwd, compact_summary, etc.

for cmd in jq python3; do
  if ! [ -x "$(command -v "${cmd}")" ]; then
    echo "ERROR: ${cmd} is not installed." >&2
    exit 1
  fi
done

log_dir="${CLAUDE_COMPACT_LOG_DIR:-${HOME}/nickolashkraus/agent-os/master/notes/logs}"

input=$(cat)

session_id=$(printf '%s\n' "${input}" | jq -r '.session_id // empty')
cwd=$(printf '%s\n' "${input}" | jq -r '.cwd // empty')
compact_summary=$(printf '%s\n' "${input}" | jq -r '.compact_summary // empty')

[ -n "${compact_summary}" ] || exit 0

# A subagent's compaction belongs to its parent's session, and a headless run
# (`claude --print`) has nobody to resume it.
[ -z "$(echo "${input}" | jq -r '.agent_id // empty')" ] || exit 0
[ "${CLAUDE_CODE_SESSION_ATTENDED:-}" != "0" ] || exit 0

# The single-quoted text is a Python program, not shell.
# shellcheck disable=SC2016
printf '%s\n' "${compact_summary}" | python3 -c '
import datetime, fcntl, re, sys, textwrap
from pathlib import Path

text = sys.stdin.read()

# Strip <analysis> block and <summary> tags.
text = re.sub(r"<analysis>.*?</analysis>", "", text, flags=re.DOTALL)
text = re.sub(r"</?summary>", "", text)
text = text.strip()

FENCE = re.compile(r"^\s*(```|~~~)")
LIST_ITEM = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+)(.*)$")
STRUCTURE = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|\||```|~~~)")
KNOWN_SECTIONS = {
    "primary request and intent",
    "key technical concepts",
    "key decisions",
    "files and code sections",
    "errors and fixes",
    "problem solving",
    "all user messages",
    "pending tasks",
    "current work",
    "optional next step",
}
# Output label and the section titles it reads, best first. Each section
# feeds one label at most.
LABELS = [
    ("Intent", (r"\bprimary request", r"\bintent\b", r"\brequests?\b", r"\bgoals?\b")),
    ("Work", (
        r"\bcurrent work\b", r"\bcurrent state\b", r"\bwork\b", r"\bstate of\b",
        r"\bprogress\b", r"\bdone\b", r"\blatest\b", r"\bstatus\b",
    )),
    ("Findings", (
        r"\btechnical concepts\b", r"\bkey decisions\b", r"\bdecisions?\b",
        r"\bfindings?\b", r"\bfacts?\b", r"\bresults?\b",
    )),
    ("Pending", (r"\bpending\b", r"\bnext steps?\b", r"\bopen\b", r"\bremaining\b")),
]
BACKGROUND = re.compile(r"\b(context|constraints?|rules?|identity|peers)\b")


def heading(line):
    """Return the title a section heading names, or None. A heading starts in
    column 0: a Markdown heading, a bold line, or a numbered line that ends
    with a colon, is bold or names a known section. Indented numbered lines
    are list items."""
    if not line.strip() or line[:1].isspace():
        return None
    markdown = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
    raw = markdown.group(1) if markdown else line.strip()
    numbered = re.match(r"^\d+\.\s+(.+)$", raw)
    title = numbered.group(1) if numbered else raw
    bold = bool(re.fullmatch(r"\*\*[^*]+(\*\*:?|:\*\*)", title))
    colon = title.replace("**", "").rstrip().endswith(":")
    title = title.replace("**", "").strip().rstrip(":").strip()
    if not title or len(title.split()) > 8:
        return None
    if markdown or bold or (numbered and (colon or title.lower() in KNOWN_SECTIONS)):
        return title.lower()
    return None


sections = []
current = None
in_fence = False
for line in text.split("\n"):
    fence_line = bool(FENCE.match(line))
    title = None if in_fence or fence_line else heading(line)
    if fence_line:
        in_fence = not in_fence
    if title is not None:
        current = (title, [])
        sections.append(current)
    elif current is not None:
        current[1].append(line)


def is_empty(body):
    return re.sub(r"[\s*.:-]", "", body).lower() in ("", "none", "n/a", "na")


def first_sentences(text, n=2):
    """Return the first n sentences. Periods inside backticks are ignored, so
    inline code like `/review --staged. Re-stage.` does not end a sentence."""
    placeholder_map = {}
    counter = [0]

    def _mask(m):
        key = f"\x00CODE{counter[0]}\x00"
        placeholder_map[key] = m.group(0)
        counter[0] += 1
        return key

    masked = re.sub(r"`[^`]+`", _mask, text.strip())
    sentences = re.split(r"(?<=[.!?])\s+", masked)
    result = " ".join(sentences[:n]).strip()
    for key, val in placeholder_map.items():
        result = result.replace(key, val)
    return result


def fill(text, width=79, **kwargs):
    # Paths, URLs and identifiers stay whole on one line.
    return textwrap.fill(
        text, width=width, break_on_hyphens=False, break_long_words=False, **kwargs
    )


def wrap_paragraph(text, width=79):
    return fill(text, width=width)


def render_block(text, width=79, max_items=5, max_fence=20):
    """Wrap list items with their continuation lines and plain paragraphs.
    Keep the first max_items list items. Tables and fenced blocks are copied
    as written, with a long fence cut to max_fence lines."""
    out, para, fence = [], [], None
    item = None
    items = 0
    skipping = False

    def flush():
        nonlocal item
        if item:
            prefix, parts = item
            out.append(fill(
                prefix + " ".join(parts), width=width,
                subsequent_indent=" " * len(prefix),
            ))
            item = None
        if para:
            out.append(fill(" ".join(para), width=width))
            para.clear()

    def emit_fence(lines):
        if len(lines) > max_fence + 2:
            hidden = len(lines) - max_fence - 2
            lines = lines[:max_fence + 1] + [f"[... {hidden} more lines]", lines[-1]]
        out.extend(line.rstrip() for line in lines)

    for line in text.split("\n"):
        if fence is not None:
            fence.append(line)
            if FENCE.match(line):
                if not skipping:
                    emit_fence(fence)
                fence = None
            continue
        if FENCE.match(line):
            flush()
            fence = [line]
            continue
        if line.strip().startswith("|"):
            flush()
            skipping = False
            out.append(line.rstrip())
            continue
        m = LIST_ITEM.match(line)
        if m:
            flush()
            items += 1
            skipping = items > max_items
            if not skipping:
                item = [m.group(1), [m.group(2).strip()]]
            continue
        if not line.strip():
            flush()
            if out and out[-1] != "":
                out.append("")
            continue
        if line[:1].isspace() and (item or skipping):
            if item:
                item[1].append(line.strip())
            continue
        if item:
            flush()
        skipping = False
        para.append(line.strip())
    if fence is not None and not skipping:
        emit_fence(fence)
    flush()
    return "\n".join(out).strip()


def format_section(label, text, max_sentences=3):
    lines = text.split("\n")
    first = next((i for i, line in enumerate(lines) if STRUCTURE.match(line)), None)
    if first is None:
        return wrap_paragraph(f"**{label}**: {first_sentences(text, max_sentences)}")
    prose = " ".join(line.strip() for line in lines[:first]).strip()
    body = render_block("\n".join(lines[first:]))
    if prose:
        return wrap_paragraph(f"**{label}**: {first_sentences(prose, 2)}") + "\n" + body
    return f"**{label}**:\n{body}"


bodies = [
    (title, textwrap.dedent("\n".join(lines)).strip())
    for title, lines in sections
]
bodies = [(title, body) for title, body in bodies if not is_empty(body)]
parts = []
used = set()
for label, keys in LABELS:
    pick = next(
        (
            i
            for key in keys
            for i, (title, _) in enumerate(bodies)
            if i not in used and re.search(key, title)
        ),
        None,
    )
    if pick is not None:
        used.add(pick)
        parts.append(format_section(label, bodies[pick][1]))

if not parts:
    # A free-form summary: its first section that is not background, or the
    # text itself when it has no headings.
    body = next((b for t, b in bodies if not BACKGROUND.search(t)), None)
    if body or (not sections and text):
        parts.append(format_section("Summary", body or text))
if parts:
    summary = "\n\n".join(parts)
else:
    sys.exit(0)

log_dir, cwd, session_id = sys.argv[1:]
directory = Path(cwd).resolve()
name = directory.name
# Qualify linked worktrees so a new entry under "master" can be restored
# without guessing the repository from words in the summary.
if (directory / ".git").is_file() and (directory.parent / "HEAD").is_file():
    name = f"{directory.parent.name}/{name}"

now = datetime.datetime.now()
path = Path(log_dir) / now.strftime("%Y/%m/%Y-%m-%d.md")
path.parent.mkdir(parents=True, exist_ok=True)
with path.open("a+", encoding="utf-8") as log:
    fcntl.flock(log, fcntl.LOCK_EX)
    log.seek(0, 2)
    if log.tell() == 0:
        log.write(f"# {now:%Y-%m-%d}\n")
    log.write(f"\n## {now:%H:%M} | {name} | {session_id}\n\n{summary}\n")
' "${log_dir}" "${cwd}" "${session_id}"
