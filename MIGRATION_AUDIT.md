# MAYABANDHAN migration audit — 2026-12-24

## Current repository and production state
- Repository: `isimranyt-afk/MAYABANDHAN`; production branch: `main`.
- Render service: `srv-dcjag0egekts7399vro0`, configured with the Free plan and Docker runtime. Production remains on the existing deployed commit `70bcac59d39f3905b43cee5c956667aefb7181ad`; no migration deploy was triggered during this work.
- Safety branch: `backup-live-2026-12-23`.
- PR #10 (non-destructive startup/schema fix) and PR #12 (Hindi-script activity replies) are merged. The stale duplicate PR #11 is closed, not merged.
- Working branch for the PostgreSQL migration: `feature/neon-postgres-runtime-2026-12-24`.

## Runtime database status — important
- The live application still uses SQLite directly. `app/main.py` calls `sqlite3.connect`, uses SQLite SQL/metadata constructs, has 22 `INSERT OR REPLACE` statements, 12 `INSERT OR IGNORE` statements, SQLite backup code, and multiple `lastrowid` dependencies.
- Render has a `DATABASE_URL` environment variable, but this alone does not switch the runtime to PostgreSQL.
- Render Free has no persistent disk. The current SQLite file is not durable across restarts/redeploys.
- Do not deploy a partial adapter or simply change the database URL. A correct port must cover SQL dialect and conflict behavior, row/cursor semantics, generated IDs, schema initialization, backup/restore, and integration tests.
- The Render service has no configured health-check path. Recent logs show successful startup and successful responses for the home page, session, announcement, registration, profile, and live-chat endpoints. These logs do not prove PostgreSQL persistence.
- The service metadata reports `plan=free`; its separate `buildPlan=starter` field is inconsistent. Do not apply `render.yaml`, which configures paid Starter resources and a persistent disk, without explicit approval.

## Neon schema preparation
- Neon project: `old-pine-21436164`; production branch: `br-summer-credit-bimd8fqd`; database: `neondb`.
- The production Neon database now contains the 27 required `app_*` tables for the current runtime model, including the core account, message, profile-state, QA/cache, admin, and feature-index tables.
- PostgreSQL identity/sequence defaults are present for generated-ID tables. The missing runtime indexes, including the partial unique story-like index, were added.
- Read-only inspection found zero rows in the checked user/account/message tables and zero rows in `app_qa` at the time of inspection. A rollback-only schema probe successfully inserted representative rows into user/auth, message, live-message, status/story, unknown/admin-draft, announcement, QA, multilingual-QA, and answer-cache tables; the transaction was rolled back. Generated IDs and the story-like partial unique index were present. The Neon database has not yet been connected to the running application.
- Runtime-to-Neon table mapping prepared: `qa→app_qa`, `users→app_users`, `auth_accounts→app_auth_accounts`, `auth_remember_tokens→app_auth_remember_tokens`, `auth_recovery_devices→app_auth_recovery_devices`, `auth_password_resets→app_auth_password_resets`, `auth_attempts→app_auth_attempts`, `live_presence→app_live_presence`, `live_messages→app_live_messages`, `user_statuses→app_user_statuses`, `story_interactions→app_story_interactions`, `messages→app_messages`, `photo_state→app_photo_state`, `unknown→app_unknown`, `answer_cache→app_answer_cache`, `romantic_qa→app_romantic_qa`, `multilingual_qa→app_multilingual_qa`, `multilingual_qa_rotation→app_multilingual_qa_rotation`, `dataset_migrations→app_dataset_migrations`, `reminder_state→app_reminder_state`, `input_translation_cache→app_input_translation_cache`, `learned_match→app_learned_match`, `admin_auth→app_admin_auth`, `admin_drafts→app_admin_drafts`, `announcements→app_announcements`, `qa_features→app_qa_features`, `qa_feature_df→app_qa_feature_df`.
- Constraint audit: primary keys and account email/phone uniqueness are present; account, password-reset, remember-token, and recovery-device records reference `app_users`. QA corpus tables intentionally remain non-unique on question keys to preserve multi-answer rotation. The story-like partial unique index is separate from ordinary table constraints and was validated by the rollback-only probe.
- Additional runtime-dialect findings: SQLite's implicit `rowid` is used by multilingual answer rotation, and `SELECT last_insert_rowid()` is used by chat-event creation. Neon `app_multilingual_qa` originally lacked an explicit row identifier; an additive identity `id` primary key has now been added and verified. The application query still needs to change from `rowid` to `id`. Three `lastrowid` uses and chat-event ID retrieval must be rewritten using PostgreSQL `INSERT ... RETURNING id`.
- Other required compatibility work confirmed in source: `INSERT OR REPLACE` (22 occurrences) must be translated into explicit conflict-target UPSERTs; `INSERT OR IGNORE` (12 occurrences) must preserve each table's actual uniqueness semantics; the admin SQLite backup endpoint must be redesigned as a PostgreSQL export/backup; and `COLLATE NOCASE` needs a PostgreSQL-compatible case-insensitive ordering. A naïve `?` placeholder or table-name replacement alone is insufficient.
- The schema uses `app_*` table names while the application SQL uses unprefixed names. The mapping must be implemented consistently in the adapter or schema before runtime cutover.
- Schema preparation is not the same as runtime migration; do not report the app as migrated.

## Legacy archive and content restoration
The historical archive files are not present in the current repository or deployed Render container. The import script expects `trans_multi.json`, `profile_tr.json`, `ai_cache.json`, `i18n_cache.json`, and `smart.db`. Historical archive row counts are not proof those records exist in the current production database. Full A–Z legacy content restoration cannot be claimed without the source archive/database. Telegram tokens, user IDs, pin state, and logs remain excluded.

## Authentication and product features
The codebase includes email-or-mobile registration/password login, signed HttpOnly sessions, protected user routes, login throttling, logout, and account deletion. Email/SMS OTP delivery and password-reset delivery are not configured. The PWA is installable through supported mobile browsers; a signed APK is not part of this deployment.

## Verification and remaining work
- The deployed production commit `70bcac59d39f3905b43cee5c956667aefb7181ad` has a successful GitHub Actions CI run: 51 tests passed (3 deprecation warnings). The App checks and Category Q&A v3 checks also completed successfully. This verifies the current SQLite-backed build, not a PostgreSQL migration.
1. Implement a complete SQLite-to-PostgreSQL runtime layer and schema mapping; preserve SQLite behavior where needed and cover generated IDs and transaction semantics.
2. Add integration tests against a disposable Neon branch (or local PostgreSQL) for startup, registration/login, chat history, live messaging, stories, admin operations, QA lookup/import, cache writes, and backup/export.
3. Obtain the original legacy archive/database before claiming full content restoration.
4. Run all CI checks, deploy only after passing, then verify live health and persistence with a rollback path.

**Status: migration not complete.** Production remains on the previously deployed version; Neon schema preparation is complete for the current known tables, but the runtime adapter, integration tests, legacy archive restoration, and final production cutover are outstanding.


## Follow-up verification — 2026-12-24 afternoon
- Rechecked Neon column metadata for the multilingual rotation path and core tables. `app_multilingual_qa.id` is a generated identity column; `app_multilingual_qa_rotation.last_rowid` remains the persisted rotation cursor. The app source still selects SQLite `rowid`, so the PostgreSQL runtime port must change that query to use the explicit `id` while retaining deterministic ordering and rotation semantics.
- Confirmed the old PR #11 duplicated the Hindi-script fix already merged in PR #12 and closed the stale PR. No production branch, deployment, user data, or database rows were changed.


## Runtime SQL inventory — deeper source scan (2026-12-24)
A complete scan of the current 5,578-line `app/main.py` (465,187 characters) confirmed the following exact compatibility surface:
- 6 direct `sqlite3.connect` call sites (including schema initialization, the shared connection helper, and four backup implementations); one `sqlite3.Row` configuration.
- 22 `INSERT OR REPLACE` statements and 12 `INSERT OR IGNORE` statements.
- 3 cursor `lastrowid` reads and 1 `SELECT last_insert_rowid()` in the event/message flow.
- 10 references to SQLite `rowid`, including the multilingual QA rotation query.
- 1 `PRAGMA` reference, one `COLLATE NOCASE` ordering clause, and 4 SQLite `source.backup(target)` backup implementations.
- 3 dynamic `sqlite_master` table-existence checks used by legacy translation/profile fallback.
- The SQL inventory includes 416 source lines containing SQL/metadata statements. The application has multiple distinct transaction and commit/close patterns; a thin placeholder converter is not enough.
- This scan was performed against the migration feature branch, not production. No application runtime code or production configuration was changed in this pass.

### Required implementation boundaries
1. Introduce a backend-aware connection/cursor abstraction only after explicitly specifying row mapping, parameter binding, autocommit/transaction lifetime, error handling, and generated-ID retrieval.
2. Port schema initialization and additive column checks to PostgreSQL catalog queries/migrations; do not execute SQLite DDL on Neon.
3. Rewrite every `INSERT OR REPLACE` by table-specific conflict keys. In particular, replacement semantics must not accidentally delete referenced user rows or reset unrelated columns.
4. Rewrite `INSERT OR IGNORE` according to each table's actual unique constraints; for tables without a matching unique key, preserve ordinary insert behavior rather than silently suppressing rows.
5. Replace `rowid` rotation with explicit stable identity ordering, and replace all four generated-ID retrieval paths with `RETURNING id`.
6. Replace SQLite catalog introspection and all three backup implementations with PostgreSQL-safe equivalents; test export/restore separately.
7. Run the complete test suite against SQLite (regression) and a disposable Neon/PostgreSQL database (runtime integration) before any production cutover.


## Runtime inventory correction and identity verification — 2026-12-24
A fresh full-file scan of the migration branch corrected earlier inventory totals:
- Direct `sqlite3.connect`: 6 occurrences, not 10.
- SQLite `rowid`: 10 occurrences, not 14.
- `PRAGMA`: 1 occurrence, not 2.
- SQLite `source.backup(target)`: 4 occurrences, not 3.
- `sqlite_master`: 3 dynamic table-existence checks.
- `INSERT OR REPLACE`: 22; `INSERT OR IGNORE`: 12; generated-ID reads: 3 `lastrowid` plus 1 `last_insert_rowid()`.
Neon `information_schema.columns` independently confirms that `app_multilingual_qa.id`, `app_unknown.id`, and `app_admin_drafts.id` are all `GENERATED BY DEFAULT AS IDENTITY`. Their three tables were also confirmed empty at verification time. PostgreSQL's `describe_table_schema` omits identity metadata from its displayed column default, so `column_default = NULL` must not be misread as a missing generated-ID mechanism. A tentative additive ALTER was rejected by PostgreSQL because the multilingual ID was already identity; the transaction failed atomically and made no schema changes.
The corrected inventory is an audit-only update. The running application remains SQLite-backed; no deployment or production runtime cutover was performed.


## Conflict-semantics audit — 2026-12-24
A source scan grouped all conflict-style inserts by target table, then Neon constraints were inspected for each corresponding key:
- `INSERT OR REPLACE` targets and correct PostgreSQL conflict keys:
  - `dataset_migrations` → `ON CONFLICT (name)` (1 source call).
  - `auth_password_resets` → `ON CONFLICT (user_id)` (1 source call).
  - `learned_match` → `ON CONFLICT (question)` (17 source calls).
  - `answer_cache` → `ON CONFLICT (character_id, language, question)` (2 source calls).
  - `input_translation_cache` → `ON CONFLICT (question)` (1 source call).
  Each target matches a verified primary/unique key in Neon. The intended replacement columns still need explicit per-statement `DO UPDATE SET` clauses in the runtime port.
- All 12 `INSERT OR IGNORE` statements target `qa_features`. Both the SQLite source DDL and Neon schema define only non-unique `feature` and `qa_key` columns; Neon has a non-unique feature lookup index, not a unique constraint. Therefore SQLite's OR IGNORE does not suppress duplicate rows here: the PostgreSQL equivalent is a normal INSERT, not `ON CONFLICT DO NOTHING`.
- This closes the conflict-target discovery step, but does not implement the runtime SQL rewrite. No production data or deployment was changed.


## Additional schema parity fix — 2026-12-24
- Compared the remaining Neon admin/feature tables against the source SQLite DDL.
- Found one concrete constraint mismatch: source `admin_auth` enforces `CHECK(id=1)`, while Neon `app_admin_auth` previously had only its primary key.
- Added the missing additive PostgreSQL constraint `app_admin_auth_id_check CHECK (id = 1)` to the Neon production branch and re-read the table definition to verify it is present.
- The table was empty at the time of the change. No rows were modified or deleted; no Render deployment or production application code change was made.
