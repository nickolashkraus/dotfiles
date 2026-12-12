// Applies the Drive changes the organize-gdrive skill cannot make itself.
//
// The skill creates a plain-text file titled `organize-gdrive-plan <stamp>`
// in My Drive holding `{"ops": [...]}`. A five-minute trigger runs
// `runQueue`, applies each op, writes `organize-gdrive-done <stamp>` with the
// per-op results, and trashes the plan. Only files owned by the script's user
// are read as plans or changed.
//
// Ops:
//   {"id": "...", "parent": "<folder ID>", "title": "..."}  Move and/or rename
//   {"id": "...", "trash": true}  Trash an empty folder or a shortcut

const PLAN_PREFIX = 'organize-gdrive-plan';
const DONE_PREFIX = 'organize-gdrive-done';
const DONE_TTL_DAYS = 7;
const MAX_OPS = 200;

function install() {
  ScriptApp.getProjectTriggers().forEach((t) => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('runQueue').timeBased().everyMinutes(5).create();
}

function runQueue() {
  const plans = DriveApp.searchFiles(
    `title contains '${PLAN_PREFIX}' and 'me' in owners and trashed = false`,
  );
  while (plans.hasNext()) {
    const plan = plans.next();
    if (!plan.getName().startsWith(PLAN_PREFIX)) continue;
    let results;
    try {
      if (plan.getMimeType() !== MimeType.PLAIN_TEXT) {
        throw new Error(`plan must be text/plain, got ${plan.getMimeType()}`);
      }
      const ops = JSON.parse(plan.getBlob().getDataAsString()).ops;
      if (ops.length > MAX_OPS) throw new Error(`more than ${MAX_OPS} ops`);
      results = applyOps(ops);
    } catch (e) {
      results = [{ error: String(e) }];
    }
    const stamp = plan.getName().slice(PLAN_PREFIX.length).trim();
    DriveApp.createFile(
      `${DONE_PREFIX} ${stamp}`,
      JSON.stringify({ plan: plan.getId(), results }, null, 1),
      MimeType.PLAIN_TEXT,
    );
    plan.setTrashed(true);
  }
  expireDone();
}

function applyOps(ops) {
  const me = Session.getEffectiveUser().getEmail();
  return ops.map((op) => {
    try {
      return op.trash ? trashOp(op) : moveOp(op, me);
    } catch (e) {
      return { id: op.id, error: String(e) };
    }
  });
}

function moveOp(op, me) {
  const file = DriveApp.getFileById(op.id);
  if (file.getOwner().getEmail() !== me) {
    return { id: op.id, error: 'not owned by me; a move would pull it out of its owner\'s Drive' };
  }
  if (op.parent) file.moveTo(DriveApp.getFolderById(op.parent));
  if (op.title) file.setName(op.title);
  return { id: op.id, ok: true, name: file.getName(), parent: op.parent || null };
}

function trashOp(op) {
  let folder = null;
  try {
    folder = DriveApp.getFolderById(op.id);
  } catch (e) {
    // Not a folder; fall through to the shortcut check.
  }
  if (folder) {
    if (folder.searchFiles('trashed = false').hasNext() ||
        folder.searchFolders('trashed = false').hasNext()) {
      return { id: op.id, error: 'folder not empty' };
    }
    folder.setTrashed(true);
    return { id: op.id, ok: true, trashed: true };
  }
  const file = DriveApp.getFileById(op.id);
  if (file.getMimeType() !== MimeType.SHORTCUT) {
    return { id: op.id, error: 'only empty folders and shortcuts are trashed' };
  }
  file.setTrashed(true);
  return { id: op.id, ok: true, trashed: true };
}

function expireDone() {
  const cutoff = Date.now() - DONE_TTL_DAYS * 864e5;
  const done = DriveApp.searchFiles(
    `title contains '${DONE_PREFIX}' and 'me' in owners and trashed = false`,
  );
  while (done.hasNext()) {
    const f = done.next();
    if (f.getName().startsWith(DONE_PREFIX) && f.getDateCreated().getTime() < cutoff) {
      f.setTrashed(true);
    }
  }
}
