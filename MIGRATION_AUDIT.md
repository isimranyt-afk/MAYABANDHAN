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

## Source-module behavior comparison
- `duo_ai.py`: provider fallback, answer cache, and text translation have app-native equivalents in `ask_provider`, per-user `answer_cache`, and the legacy cache lookup path. Telegram-specific thread-local language state is replaced by the web request's explicit `language` field.
- `duo_trans.py`: multilingual question/answer matching is now read from `legacy_translations` when imported; Bengali matching continues through the app QA matcher. Its background translation-generation worker and Telegram admin status messages are not ported.
- `profile_tr.py`: pretranslated profile text is now looked up through `legacy_profile_translations`; the existing profile-intent and profile-response engine remains app-native. The old background AI translation worker is not ported.
- `smart_hook.py`: token/feature extraction and indexed candidate ranking are implemented by `_smart_tokens`, `_smart_features`, and `qa_answer`; the importer can merge matching legacy feature associations.
- `character_engine.py`: profile data, intent detection, character response selection, and per-character photo rotation are represented by `profiles.json`, `profile_intents`, `profile_reply`, and `photo_state`.
- `duo_fix.py`: Telegram pin management and Telegram reply-keyboard behavior are platform-specific; the web app has its own home/language navigation and admin controls, so those Telegram mechanics are intentionally not copied.
- `duo_typing.py`: Telegram chat-action calls are platform-specific; the web app uses its own client-side typing indicator.

The automated suite now covers registration/login sessions and the imported translation/profile/AI/i18n lookup functions. Latest GitHub Actions verification passed: 22 tests passed, JavaScript syntax check passed, and Python compilation passed (3 deprecation warnings only). The latest Render deployment is live.
