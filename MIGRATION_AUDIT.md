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

Added email-or-mobile-number account registration and password login, signed HttpOnly sessions, protected per-user routes, login throttling, logout, and account deletion of credentials. First-time visitors are now guided to create an account before signing in. This uses passwords (minimum eight characters); email/SMS OTP delivery and password reset are not configured. Fixed the InshaAllah composer button action and made the install control visible. The PWA cache version is bumped so installed phones can fetch the new screen.

The chat runtime now has lookup paths for imported multilingual Q&A, profile translations, and the legacy AI/interface caches. A local migration verification against the supplied archive loaded all four JSON datasets (6,611 / 1,104 / 23 / 40 rows) and matched 2,010,535 legacy smart-feature associations against the current app Q&A corpus. This verifies the migration mapping, not a production import.

## Still requiring production setup and verification
The migration importer has not yet been run against the live database because the original archive datasets are not present in the deployed repository/container. The runtime lookup code is ready to use those tables once the import is run. Production currently runs on Render's Free plan with no persistent disk, so account credentials and chat history stored in SQLite can be lost on a restart or redeploy. `render.yaml` describes a Starter web service with a 1 GB persistent disk and generates an `AUTH_SECRET`, but applying that configuration would change the service to a paid plan and requires the owner's explicit billing approval. The current app is PWA-installable from Android Chrome; a signed standalone APK is not included in this deployment.

Added CI checks for Python compilation, JavaScript syntax, and pytest. The latest CI run is being used to verify the login changes before calling them complete.

## Deliberately excluded
Telegram bot tokens, Telegram user IDs, pin state, Telegram logs, and other Telegram-only runtime state are not copied into the web app. Those are credentials or platform-specific user records, not portable app knowledge.

## Source modules
The legacy modules `duo_ai.py`, `duo_trans.py`, `profile_tr.py`, `smart_hook.py`, `duo_fix.py`, `duo_typing.py`, and `character_engine.py` require function-level behavioral comparison. Some behavior already has app-native equivalents, but this audit does not claim a one-to-one port.
