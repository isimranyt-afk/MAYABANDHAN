# Legacy archive migration audit

Source: the five-part archive supplied on 2026-12-20, extracted as `duo_backup/`.

## Data inventories confirmed
- `trans_multi.json`: 6,611 multilingual Q&A translation records.
- `profile_tr.json`: 1,104 translated profile strings.
- `ai_cache.json`: 23 cached AI answers.
- `i18n_cache.json`: 40 interface translation cache entries.
- `smart.db`: SQLite tables `q` (91,427 rows), `t` (643,393 rows), `df` (14,969 rows).
- Profile definitions and Q&A text lists are already used by the app's existing startup loader.

## Work started in this change
Added `scripts/import_legacy_data.py` to migrate the four JSON caches and all three original smart.db tables into dedicated, namespaced tables in the app database. It is repeatable and does not overwrite user, message, or current app tables. The importer now also merges matching legacy smart features into the app's `qa_features` index so the matcher can use them after the import runs.

Added email-or-mobile-number account registration and password login, signed HttpOnly sessions, protected per-user routes, login throttling, logout, and account deletion of credentials. This uses passwords (minimum eight characters); email/SMS OTP delivery and password reset are not configured. Added a visible InshaAllah composer button and bumped the PWA cache version so installed phones receive the updated screen.

## Still requiring runtime integration and verification
The four JSON cache datasets still need to be wired into chat lookup and profile translation paths. The importer has not yet been run against production. Production currently runs on Render's Free plan with no persistent disk, so account credentials and chat history stored in SQLite can be lost on a restart or redeploy. Durable login/history needs persistent storage (which may require a paid plan or external database) before this can be called production-complete.

## Deliberately excluded
Telegram bot tokens, Telegram user IDs, pin state, Telegram logs, and other Telegram-only runtime state are not copied into the web app. Those are credentials or platform-specific user records, not portable app knowledge.

## Source modules
The legacy modules `duo_ai.py`, `duo_trans.py`, `profile_tr.py`, `smart_hook.py`, `duo_fix.py`, `duo_typing.py`, and `character_engine.py` require function-level behavioral comparison. Some behavior already has app-native equivalents, but this audit does not claim a one-to-one port.
