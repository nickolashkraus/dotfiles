#!/usr/bin/osascript -l JavaScript
// Removes the `source=copy_link` query parameter that Notion appends to every
// copied link. Runs as io.nickolaskraus.clean-notion-links, polling the
// general pasteboard's change count. Only a clipboard holding a single Notion
// URL is rewritten, so copied rich text is never touched.
//
// Usage: clean-notion-links.js [--clean <url>]
//   --clean <url>  Print the cleaned URL and exit (used by the tests).

ObjC.import("AppKit");

const NOTION_URL = /^https:\/\/(?:[\w-]+\.)*notion\.(?:so|com|site)\/\S*$/;
const POLL_SECONDS = 0.5;
// JXA cannot drain an autorelease pool, so a loop that never returns would
// keep every autoreleased object. The script exits after an hour instead, and
// the agent's KeepAlive starts a fresh process.
const POLLS_PER_RUN = 3600 / POLL_SECONDS;

function clean(text) {
  if (!NOTION_URL.test(text)) {
    return null;
  }
  const cleaned = text.replace(
    /([?&])source=copy_link(&|#|$)/,
    (match, separator, next) => {
      if (next === "&") {
        return separator;
      }
      return next;
    },
  );
  return cleaned === text ? null : cleaned;
}

function watch() {
  const pasteboard = $.NSPasteboard.generalPasteboard;
  let seen = pasteboard.changeCount;
  for (let poll = 0; poll < POLLS_PER_RUN; poll++) {
    delay(POLL_SECONDS);
    const count = pasteboard.changeCount;
    if (count !== seen) {
      seen = count;
      const text = ObjC.unwrap(
        pasteboard.stringForType($.NSPasteboardTypeString),
      );
      const cleaned = typeof text === "string" ? clean(text.trim()) : null;
      if (cleaned) {
        pasteboard.clearContents;
        pasteboard.setStringForType($(cleaned), $.NSPasteboardTypeString);
        seen = pasteboard.changeCount;
      }
    }
  }
}

function run(argv) {
  if (argv[0] === "--clean") {
    return clean(argv[1]) ?? argv[1];
  }
  watch();
}
