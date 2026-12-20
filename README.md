# Love Is Everything

A mobile-first companion chat app built from the MAYABANDHAN bot project.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

## Configuration

Provider credentials are read only from server-side environment variables:

- `GEMINI_API_KEY`
- `GROQ_API_KEY`
- `OPENROUTER_API_KEY`
- `SAMBANOVA_API_KEY`
- `COHERE_API_KEY`

Optional model overrides: `GEMINI_MODELS`, `GROQ_MODEL`, `OPENROUTER_MODEL`, `SAMBANOVA_MODEL`, `COHERE_MODEL`.

Never commit API keys to source control or put them in the Android client.

## Android

The Android project is a WebView shell that loads the deployed HTTPS app. Build a debug APK with:

```bash
gradle --no-daemon -p android assembleDebug
```

The APK is not a fully offline app; it needs the hosted backend and an internet connection.

## Data

The backend uses SQLite at `$DATA_DIR/maya.db` (defaults to the repository's `data/` directory). Use persistent storage for `DATA_DIR` in production; ephemeral container storage can lose chat history after restarts or redeploys.

## Current scope

- Five independent character chats and per-character message history.
- Bengali, Hindi and English UI selection.
- Original profile and QA knowledge imported from the source archive.
- Server-side AI provider fallback and answer caching.
- Per-character photo rotation metadata is stored with chat history. All 50 original profile photos are deployed as an optimized sprite at `app/static/photos/profile-photos-50.webp` and are used by character cards and photo replies.
