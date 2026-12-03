# Function Health

## Operational Runbooks

Runbook content lives in on-demand skills to keep this rule file
behavior-focused. Invoke the relevant skill when you need the procedure:
`fh-auth` (logins, tokens, Cloud Run proxy), `fh-database` (Cloud SQL Auth
Proxy), `fh-databricks`, `fh-datadog`, `fh-kubernetes` (GKE kubeconfig) and
`fh-accounts` (my FH user and Dev QA accounts).

## Function Health Connectors

The claude.ai connectors on my personal account (Gmail, Calendar, Drive,
Slack) are signed in to my personal accounts. The Function Health ones live
on the Enterprise seat behind `claude-fh`. Retrieve FH data from them with a
headless `claude-fh` call, and do the rest of the work in the personal
session.

- **Call**: Run this from Bash. It is the `claude-fh` wrapper without the
  interactive shell that `zsh -ic` would need. Name `opus`, since the FH org
  default is Sonnet.

  ```bash
  CLAUDE_CONFIG_DIR="$HOME/.claude-fh" claude \
    --dangerously-skip-permissions -p --model opus "<prompt>"
  ```
- **Retrieval only**: The prompt names the tools, the queries, the window and
  the exact shape of the reply. The analysis, writing and decisions stay in
  the personal session. The call sends, posts and edits nothing unless the
  prompt assigns one named write, and the usual rules still bind it (Slack
  drafts only, no permanent deletes).
- **Not SendMessage**: Sessions register under their own config directory
  (`~/.claude/sessions`, `~/.claude-fh/sessions`), so a personal session and
  a `claude-fh` session cannot list or message each other.
- **Large reads**: Split a big retrieval into several calls run in the
  background, each writing its result to the scratchpad. One Bash call times
  out after 10 minutes.
- **Drive**: Read FH Drive with `GWS_PROFILE=function gws`, per
  @rules/gws.md. The FH Drive connector writes only files it created, so it
  cannot move or rename Gemini notes either.

## Reading Prod Data

When a question needs a service's own Prod rows (whether a migration ran,
a catalog or mapping row, an order count), read that service's Postgres. Do not
send the question to Databricks, and do not stop at "no Prod read path".

- **Request read-only through ConductorOne (C1)**: If my account cannot
  connect, request the instance's `ro` group with `cone`, following the
  `fh-database` skill. A read-only request needs no separate yes from me. Say
  what was requested, then carry on while an owner approves.
- **Never more than `ro`**: An `rw` or `adm` request needs my yes for that
  request.
- **A refused request is not a detour sign**: Report it. Do not reach for
  another instance, a wider role or Databricks to get around it.
- **Databricks is for the lakehouse**: Cross-service analytics, history
  a service no longer holds and column tags. It is a replicated copy with
  masked columns, so it cannot confirm a service's current state.

## Backend Coding Conventions

### Architecture

Services use a 6-layer pattern: `api/` -> `schemas/` -> `services/` ->
`models/` -> `listeners/` -> `utils/`. Dependencies flow top-down only. Never
import upward (e.g., models must not import services).

### Transaction Management

The API layer commits; services never call `db.commit()`. This keeps services
composable across multiple calls in one transaction.

### Error Handling

- Services raise custom domain exceptions (`ServiceError`, `NotFoundError`,
  `InvalidTransitionError`, `GraphQLError`, `OptimisticLockingError`), never
  `HTTPException`.
- Custom exceptions take context as a dict in the second positional arg: `raise
  NotFoundError("msg", {"id": val})`. No custom `__init__`.
- The API layer registers exception handlers that convert domain exceptions to
  HTTP responses.
- Never log an error then raise. The global exception handler logs
  automatically. Duplicate logging wastes GCP budget and clutters analysis.
- Always chain exceptions with `from e`.

### Logging

- Structured logging via `extra={"json_fields": {...}}`.
- Cast UUIDs to `str()` inside `json_fields`.
- Use `exc_info=e` (not `exc_info=True`).
- Use pattern strings in logger calls (no f-strings) so identical messages
  aggregate.

### Database

- SQLModel over plain SQLAlchemy.
- Every foreign key must have `index=True`.
- Soft delete via indexed `deleted_at` field, not row removal.
- `AuditMixin` provides `created_at`/`updated_at`/`created_by`.
- Access models through module namespace (`gifting.Patient`, not bare
  `Patient`).
- `SessionDep` type alias lives in `app/utils/dependencies.py`.
- `expire_on_commit=False` on the session factory.
- `get_session_maker()` cached with `@functools.lru_cache(maxsize=1)`.
- Audit trails use SQLAlchemy `after_update` event listeners in
  `app/listeners/audit_trail.py`.

### Pub/Sub

- Push endpoints: Route prefix `/api/v1/pubsub/push_subscriptions`; function
  names end with `_subscription`; route constants end with `_EVENT`; OIDC token
  auth; handlers must be idempotent.
- Pull subscriptions: Inherit `BaseSubscriptionService[PayloadType]`;
  `_process_event` must not commit or rollback; dead letter after 5 attempts;
  subscription names lowercase-with-hyphens ending `-subscription`.
- Schemas: `PubSubMessage` > `Message` > `MessageAttributes` hierarchy; event
  schemas end in `Event`; `PubSubTopics` class for centralized topic IDs; check
  `GOOGLE_CLOUD_PROJECT` before publishing (silently skip if unset); publish
  then commit DB.

### GraphQL (Strawberry)

- All mutations require `permission_classes=[permission.IsAuthorized]`.
- Class naming: `MutationEntityName`, `QueryEntityName`.
- `info: "context.Info"` (string annotation with quotes).
- Use `strawberry.UNSET` for optional update fields, not `None`.
- `db` from `info.context.db`; `user` from `info.context.user`.

### Pagination

- Use `CursorWithTotalPage[T]` from `fastapi-pagination`.
- Always add a default `order_by(models.Item.id)` for cursor stability.
- Ordering convention: `field` (asc), `-field` (desc).

### Finite State Machines

- Use the `transitions` library with a dedicated state manager class.
- Define a `TERMINAL_STATES` constant.
- Make transitions idempotent (state listed in its own source list).
- Instantiate FSMs in the service layer only, never on models.

### Constants and TODOs

- `typing.Final` for all constants; immutable collections only (`tuple`,
  `frozenset`), never `list` or `set`.
- TODO format: Follow @rules/git.md. The exception is a repo whose ruff config
  selects the `TD` rules: there the line after the TODO carries the Linear
  issue (`# FUN-123`), or `NOBUG-1` when there is none. `FIXME` is reserved for
  known bugs.

### Testing

- pytest with `asyncio_mode = "auto"`.
- `factory_boy` for test data; `pytest-httpx` for HTTP mocking.
- Database fixtures use transaction rollback.
- Unit test files named `{module}_test.py` alongside implementation.

### CI/CD

- Three standard workflows: `pytest.yml`, `ruff.yml`, `type_check.yml`.
- Python 3.12; Poetry with venv caching.
- Shared actions from `Function-Health/actions`.
- Pyright with `skip-unannotated: true`.
- Line-length 100.

### Git Conventions

Follow @rules/git.md.

## Services/Repo-specific

### Service Naming

Service names use either their repo name (`transaction-service`) or Title Case
(Transaction Service), never a hybrid like Transaction-Service.

### Member App Middleware (MAM)

Always review member-app-middleware PRs against the guidelines in
`.github/docs/CONTRIBUTING.md` before submitting.
