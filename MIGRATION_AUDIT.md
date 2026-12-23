# MAYABANDHAN migration audit — 2026-12-23

## Current repository and deployment state
- GitHub repository: `isimranyt-afk/MAYABANDHAN`, default branch `main`.
- Production Render service remains on the Free plan. No production deployment was triggered by this migration work.
- A safety branch, `backup-live-2026-12-23`, preserves the live source commit before migration fixes.
- A draft pull request contains a non-destructive startup fix: https://github.com/isimranyt-afk/MAYABANDHAN/pull/10

## Critical startup data-loss fix
The previous application startup path called `DELETE` against user-submitted unknown questions, QA tables, answer caches, and legacy import tables. This made schema initialization destructive and could erase imported datasets after a restart. The safety branch removes those startup-time deletes. Schema initialization is now additive in that branch. This fix has not been merged or deployed to production.

## Legacy archive and import status
The repository contains `scripts/import_legacy_data.py`, which can import the following archive files when they are actually available:
- `trans_multi.json`
- `profile_tr.json`
- `ai_cache.json`
- `i18n_cache.json`
- `smart.db`

A previous audit recorded counts from an archive that was available during earlier work. The source archive is not currently present in the GitHub repository or deployed Render container, so those datasets cannot be imported now. Historical row counts are not evidence that production currently contains those records. Telegram tokens, Telegram user IDs, pin state, and Telegram logs remain excluded.

## Database and durability status
- The application runtime currently uses SQLite directly (`sqlite3.connect` and SQLite-specific SQL).
- A Neon PostgreSQL project/schema exists, but the application has not been migrated to use PostgreSQL. The Neon tables previously inspected contained no user or message records.
- The Render Free service has no persistent disk. Its local SQLite file is therefore not a reliable durable store across restarts/redeploys.
- `render.yaml` currently describes a paid Starter service and persistent disk. Applying it would violate the user's Free-plan requirement; do not apply it without explicit billing approval.
- A safe PostgreSQL migration requires a tested database adapter/schema migration, data migration plan, and production verification. Merely setting `DATABASE_URL` does not migrate the SQLite runtime.

## Authentication and product features
The codebase includes email-or-mobile registration/password login, signed HttpOnly sessions, protected user routes, login throttling, logout, and account deletion. Email/SMS OTP delivery and password-reset delivery are not configured. The PWA is installable through supported mobile browsers; a signed APK is not part of this deployment.

## Latest known CI result (before the startup fix)
The latest recorded CI run on the live commit reported 37 passed and 14 failed. Failures included health response shape, character profile matching, duplicate routes, admin bootstrap, QA cache refresh, and category QA index/routing. No claim of a passing full test suite is made for the startup-fix branch until a new Actions run completes.

## Required remaining work
1. Obtain the original legacy archive/database again before claiming A–Z content restoration.
2. Port the runtime from SQLite to Neon PostgreSQL with schema compatibility and migration tests, or obtain approval for a persistent disk (not currently permitted because the user requires Free).
3. Fix the 14 known CI failures and verify the full test suite.
4. Deploy only after tests pass, then verify health, login, chat history persistence, and rollback readiness.

**Status: not complete.** The startup data-loss fix is isolated on a draft PR; legacy dataset restoration, PostgreSQL integration, CI repair, and durable production verification remain outstanding.
