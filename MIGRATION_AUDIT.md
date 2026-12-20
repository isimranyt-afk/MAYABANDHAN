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
Added `scripts/import_legacy_data.py` to migrate the four JSON caches and all three original smart.db tables into dedicated, namespaced tables in the app database. It is repeatable and does not overwrite user, message, or current app tables.

## Still requiring runtime integration and verification
The imported translation rows must be wired into chat lookup and profile translation paths; the legacy smart index must be used by the app matcher (or proven redundant against the current feature index). The migration command must be run against the production persistent database, and row counts verified through an authenticated admin/reporting path.

## Deliberately excluded
Telegram bot tokens, Telegram user IDs, pin state, Telegram logs, and other Telegram-only runtime state are not copied into the web app. Those are credentials or platform-specific user records, not portable app knowledge.

## Source modules
The legacy modules `duo_ai.py`, `duo_trans.py`, `profile_tr.py`, `smart_hook.py`, `duo_fix.py`, `duo_typing.py`, and `character_engine.py` require function-level behavioral comparison. Some behavior already has app-native equivalents, but this audit does not claim a one-to-one port.
