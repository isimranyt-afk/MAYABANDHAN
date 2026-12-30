"""SQLite-compatible PostgreSQL runtime for MAYABANDHAN.

The SQLite backend remains the default for local development and image seeding.
When DATABASE_URL is present, application queries are routed to Neon PostgreSQL.
"""
from __future__ import annotations

import json
import os
import re
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

TABLES = {
    "qa": "app_qa",
    "ai_category_custom_qa": "app_ai_category_custom_qa",
    "referral_profiles": "app_referral_profiles",
    "referrals": "app_referrals",
    "referral_reward_ledger": "app_referral_reward_ledger",
    "subscription_sessions": "app_subscription_sessions",
    "subscriptions": "app_subscriptions",
    "subscription_payments": "app_subscription_payments",
    "subscription_uploads": "app_subscription_uploads",
    "subscription_grants": "app_subscription_grants",
    "users": "app_users",
    "auth_accounts": "app_auth_accounts",
    "user_ai_credentials": "app_user_ai_credentials",
    "shared_qa": "app_shared_qa",
    "auth_remember_tokens": "app_auth_remember_tokens",
    "auth_recovery_devices": "app_auth_recovery_devices",
    "auth_password_resets": "app_auth_password_resets",
    "auth_attempts": "app_auth_attempts",
    "live_presence": "app_live_presence",
    "live_messages": "app_live_messages",
    "friend_requests": "app_friend_requests",
    "friends": "app_friends",
    "live_favorites": "app_live_favorites",
    "user_statuses": "app_user_statuses",
    "story_interactions": "app_story_interactions",
    "messages": "app_messages",
    "photo_state": "app_photo_state",
    "unknown": "app_unknown",
    "answer_cache": "app_answer_cache",
    "romantic_qa": "app_romantic_qa",
    "multilingual_qa": "app_multilingual_qa",
    "multilingual_qa_rotation": "app_multilingual_qa_rotation",
    "dataset_migrations": "app_dataset_migrations",
    "reminder_state": "app_reminder_state",
    "input_translation_cache": "app_input_translation_cache",
    "learned_match": "app_learned_match",
    "admin_auth": "app_admin_auth",
    "admin_blue_ticks": "app_admin_blue_ticks",
    "profile_photos": "app_profile_photos",
    "user_avatar_choices": "app_user_avatar_choices",
    "admin_drafts": "app_admin_drafts",
    "announcements": "app_announcements",
    "notifications": "app_notifications",
    "game_duo_invites": "app_game_duo_invites",
    "game_duo_rooms": "app_game_duo_rooms",
    "game_duo_queue": "app_game_duo_queue",
    "qa_features": "app_qa_features",
    "qa_feature_df": "app_qa_feature_df",
}
CONFLICT_KEYS = {
    "dataset_migrations": ("name",),
    "auth_password_resets": ("user_id",),
    "learned_match": ("question",),
    "answer_cache": ("character_id", "language", "question"),
    "input_translation_cache": ("question",),
}
GENERATED_ID_TABLES = {
    "live_messages", "friend_requests", "user_statuses", "story_interactions",
    "messages", "unknown", "admin_drafts", "announcements", "notifications",
}
REQUIRED_TABLES = tuple(value for key, value in TABLES.items() if key not in {'referral_profiles','referrals','referral_reward_ledger','admin_blue_ticks','profile_photos','user_avatar_choices','subscription_sessions','subscriptions','subscription_payments','subscription_uploads','subscription_grants','notifications','ai_category_custom_qa','game_duo_invites','game_duo_rooms','game_duo_queue','user_ai_credentials','shared_qa'})
OPTIONAL_BACKUP_TABLES = ('app_referral_profiles','app_referrals','app_referral_reward_ledger','app_admin_blue_ticks','app_user_avatar_choices','app_subscription_sessions','app_subscriptions','app_subscription_payments','app_subscription_uploads','app_subscription_grants','app_notifications','app_ai_category_custom_qa','app_shared_qa')


def postgres_enabled() -> bool:
    return bool(os.getenv("DATABASE_URL", "").strip())


def _replace_qmarks(sql: str) -> str:
    out, quote, i = [], None, 0
    while i < len(sql):
        ch = sql[i]
        if quote:
            out.append(ch)
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(sql[i + 1]); i += 1
                else:
                    quote = None
        elif ch in ("'", '"'):
            quote = ch; out.append(ch)
        elif ch == "?":
            out.append("%s")
        else:
            out.append(ch)
        i += 1
    return "".join(out)


def _replace_identifiers(sql: str) -> str:
    out, quote, i = [], None, 0
    names = sorted(TABLES, key=len, reverse=True)
    while i < len(sql):
        ch = sql[i]
        if quote:
            out.append(ch)
            if ch == quote:
                if i + 1 < len(sql) and sql[i + 1] == quote:
                    out.append(sql[i + 1]); i += 1
                else:
                    quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch; out.append(ch); i += 1; continue
        match = None
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < len(sql) and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            token = sql[i:j]
            match = TABLES.get(token, token)
            out.append(match); i = j
        else:
            out.append(ch); i += 1
    return "".join(out)


def _rewrite_replace(sql: str) -> str:
    m = re.match(
        r"(?is)^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+([a-z_][a-z0-9_]*)\s*\(([^)]*)\)(.*)$",
        sql,
    )
    if not m:
        return sql
    table, columns, tail = m.groups()
    keys = CONFLICT_KEYS.get(table)
    if not keys:
        raise ValueError(f"Missing PostgreSQL conflict-key definition for {table}")
    cols = [c.strip().strip('"') for c in columns.split(",")]
    updates = [c for c in cols if c not in keys]
    if not updates:
        action = "DO NOTHING"
    else:
        action = "DO UPDATE SET " + ", ".join(f"{c}=EXCLUDED.{c}" for c in updates)
    return f"INSERT INTO {table} ({columns}){tail} ON CONFLICT ({', '.join(keys)}) {action}"


def _rewrite_sql(sql: str, params):
    # Legacy translation/profile archives are optional and are not part of Neon.
    if "sqlite_master" in sql.lower():
        return None, params
    sql = _rewrite_replace(sql)
    sql = re.sub(r"(?i)\bINSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", sql)
    sql = re.sub(
        r"(?is)SELECT\s+rowid\s*,\s*answer\s+FROM\s+multilingual_qa\s+WHERE\s+language=\?\s+AND\s+key=\?\s+GROUP\s+BY\s+answer\s+ORDER\s+BY\s+rowid",
        "SELECT MIN(id) AS rowid, answer FROM multilingual_qa WHERE language=? AND key=? GROUP BY answer ORDER BY MIN(id)",
        sql,
    )
    # SQLite NOCASE is not a PostgreSQL collation. Normalize any simple\n    # column reference (qualified or unqualified) to lower(column) instead.\n    sql = re.sub(\n        r"(?i)\\b([a-z_][a-z0-9_]*(?:\\.[a-z_][a-z0-9_]*)?)\\s+COLLATE\\s+NOCASE\\b",\n        lambda match: f"lower({match.group(1)})",\n        sql,\n    )
    sql = _replace_identifiers(sql)
    sql = _replace_qmarks(sql)
    # Keep the SQL alias "rowid" so the existing answer-rotation code remains compatible.
    insert = re.match(r"(?is)^\s*INSERT\s+INTO\s+(app_[a-z0-9_]+)", sql)
    if insert:
        original = next((k for k, v in TABLES.items() if v == insert.group(1)), None)
        if original in GENERATED_ID_TABLES and not re.search(r"\bRETURNING\b", sql, re.I):
            sql = sql.rstrip().rstrip(";") + " RETURNING id"
    return sql, params


class HybridRow(dict):
    """A row supporting both sqlite3.Row-style integer and mapping access."""
    def __getitem__(self, key):
        if isinstance(key, int):
            try:
                return list(self.values())[key]
            except IndexError:
                raise IndexError(key)
        return super().__getitem__(key)


class _Cursor:
    def __init__(self, raw, connection, buffered=None):
        self.raw = raw
        self.connection = connection
        self.buffered = buffered
        self.lastrowid = connection.last_insert_id

    @property
    def rowcount(self):
        return self.raw.rowcount if self.raw is not None else (1 if self.buffered else 0)

    def _row(self, row):
        if row is None:
            return None
        names = [d.name for d in self.raw.description]
        return HybridRow(zip(names, row))

    def fetchone(self):
        if self.buffered is not None:
            row, self.buffered = self.buffered, None
            return row
        row = self.raw.fetchone() if self.raw is not None else None
        return self._row(row)

    def fetchall(self):
        rows = []
        if self.buffered is not None:
            rows.append(self.buffered); self.buffered = None
        if self.raw is not None:
            rows.extend(self._row(r) for r in self.raw.fetchall())
        return rows

    def close(self):
        if self.raw is not None:
            self.raw.close()


class _Connection:
    def __init__(self, raw):
        self.raw = raw
        self.last_insert_id = None

    def execute(self, sql, params=()):
        if re.match(r"(?is)^\s*SELECT\s+last_insert_rowid\s*\(\s*\)", sql):
            return _Cursor(None, self, HybridRow((("last_insert_rowid()", self.last_insert_id),)))
        rewritten, values = _rewrite_sql(sql, params or ())
        if rewritten is None:
            return _Cursor(None, self)
        cur = self.raw.execute(rewritten, values)
        buffered = None
        if re.search(r"\bRETURNING\s+id\s*$", rewritten, re.I):
            rawrow = cur.fetchone()
            if rawrow is not None:
                self.last_insert_id = rawrow[0]
                names = [d.name for d in cur.description]
                buffered = HybridRow(zip(names, rawrow))
        return _Cursor(cur, self, buffered)

    def executemany(self, sql, seq_of_params):
        """Execute a batch through the same SQLite-compatible SQL translation."""
        rewritten, _ = _rewrite_sql(sql, ())
        if rewritten is None:
            return _Cursor(None, self)
        cur = self.raw.cursor()
        cur.executemany(rewritten, seq_of_params)
        return _Cursor(cur, self)

    def commit(self):
        self.raw.commit()

    def rollback(self):
        self.raw.rollback()

    def close(self):
        self.raw.close()


def connect(sqlite_path):
    if not postgres_enabled():
        import sqlite3
        c = sqlite3.connect(sqlite_path)
        c.row_factory = sqlite3.Row
        return c
    import psycopg
    raw = psycopg.connect(os.environ["DATABASE_URL"], row_factory=None)
    return _Connection(raw)


def init_postgres():
    """Fail fast if the prepared Neon schema is incomplete; never auto-create tables."""
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema='public' AND table_name = ANY(%s)",
            (list(REQUIRED_TABLES),),
        ).fetchall()
        found = {r[0] for r in rows}
        missing = sorted(set(REQUIRED_TABLES) - found)
        if missing:
            raise RuntimeError("Neon schema is missing required tables: " + ", ".join(missing))
        # Additive runtime migrations for columns introduced after the initial Neon schema.
        # Existing message rows are preserved; PostgreSQL fills the new receipt field with NULL.
        conn.execute("ALTER TABLE app_live_messages ADD COLUMN IF NOT EXISTS delivered_at DOUBLE PRECISION")
        # Index the hot Live queries so unread counts, two-way message history,
        # and pending-request checks do not scan growing tables.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_receiver_read ON app_live_messages(receiver_id, read_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_receiver_sender_id ON app_live_messages(receiver_id, sender_id, id)")
        # Fast path indexes for Live call invites, responses, and signaling polls.
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_receiver_created_id ON app_live_messages(receiver_id, created, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_receiver_id ON app_live_messages(receiver_id, id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_sender_created ON app_live_messages(sender_id, created)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_content_prefix ON app_live_messages(content text_pattern_ops)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_live_messages_created ON app_live_messages(created)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_messages_created ON app_messages(created)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_user_ai_credentials (user_id TEXT PRIMARY KEY, encrypted_key TEXT NOT NULL, setup_complete BOOLEAN NOT NULL DEFAULT FALSE, updated DOUBLE PRECISION NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_shared_qa (language TEXT NOT NULL, character_id INTEGER NOT NULL, question_key TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, provider TEXT NOT NULL, created DOUBLE PRECISION NOT NULL, PRIMARY KEY(language,character_id,question_key))""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_shared_qa_question ON app_shared_qa(language,question_key)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_notifications (id BIGSERIAL PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '', created DOUBLE PRECISION NOT NULL, read_at DOUBLE PRECISION, unique_key TEXT NOT NULL, UNIQUE(user_id,unique_key))""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_notifications_user_created ON app_notifications(user_id,created DESC)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_ai_category_custom_qa (category_id INTEGER NOT NULL, language TEXT NOT NULL, question_key TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, created DOUBLE PRECISION NOT NULL, PRIMARY KEY(category_id,language,question_key))""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_ai_category_custom_qa_lookup ON app_ai_category_custom_qa(category_id,language)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_friend_requests_status_created ON app_friend_requests(status, created)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_friend_requests_sender_receiver_status_created ON app_friend_requests(sender_id, receiver_id, status, created)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_admin_blue_ticks (user_id TEXT PRIMARY KEY, granted_at DOUBLE PRECISION NOT NULL, active BOOLEAN NOT NULL DEFAULT TRUE)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_profile_photos (
            user_id TEXT PRIMARY KEY, image_data BYTEA NOT NULL,
            content_type TEXT NOT NULL DEFAULT 'image/jpeg', updated DOUBLE PRECISION NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_user_avatar_choices (
            user_id TEXT PRIMARY KEY, avatar TEXT NOT NULL, updated DOUBLE PRECISION NOT NULL)""")
        # Migrate legacy unprefixed choices into the canonical shared table.
        conn.execute("""DO $$ BEGIN
            IF to_regclass('public.user_avatar_choices') IS NOT NULL THEN
                EXECUTE 'INSERT INTO app_user_avatar_choices(user_id,avatar,updated)
                         SELECT user_id,avatar,updated FROM public.user_avatar_choices
                         ON CONFLICT(user_id) DO UPDATE SET
                         avatar=EXCLUDED.avatar, updated=GREATEST(app_user_avatar_choices.updated,EXCLUDED.updated)';
            END IF;
        END $$""")
        conn.execute("ALTER TABLE app_admin_blue_ticks ADD COLUMN IF NOT EXISTS active BOOLEAN NOT NULL DEFAULT TRUE")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_referral_profiles (
            user_id TEXT PRIMARY KEY, token TEXT NOT NULL UNIQUE, created DOUBLE PRECISION NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_referrals (
            referrer_id TEXT NOT NULL, referred_id TEXT PRIMARY KEY, created DOUBLE PRECISION NOT NULL,
            status TEXT NOT NULL DEFAULT 'registered', paid_at DOUBLE PRECISION)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_referrals_referrer_status ON app_referrals(referrer_id,status)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_referral_reward_ledger (
            user_id TEXT NOT NULL, milestone INTEGER NOT NULL, months INTEGER NOT NULL,
            created DOUBLE PRECISION NOT NULL, PRIMARY KEY(user_id,milestone))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_subscription_sessions (
            user_id TEXT PRIMARY KEY, last_activity DOUBLE PRECISION NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_subscriptions (
            user_id TEXT PRIMARY KEY, plan_id TEXT NOT NULL, started_at DOUBLE PRECISION NOT NULL,
            expires_at DOUBLE PRECISION NOT NULL, source TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_subscription_payments (
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, utr TEXT NOT NULL UNIQUE,
            amount INTEGER NOT NULL, recipient TEXT NOT NULL, status TEXT NOT NULL, screenshot_hash TEXT,
            screenshot_path TEXT NOT NULL DEFAULT '', created DOUBLE PRECISION NOT NULL,
            delete_after DOUBLE PRECISION NOT NULL)""")
        conn.execute("ALTER TABLE app_subscription_payments ADD COLUMN IF NOT EXISTS screenshot_hash TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_app_subscription_payments_hash ON app_subscription_payments(screenshot_hash)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_subscription_grants (
            user_id TEXT NOT NULL, source TEXT NOT NULL, source_id TEXT NOT NULL,
            days INTEGER NOT NULL, created DOUBLE PRECISION NOT NULL,
            PRIMARY KEY(user_id,source,source_id))""")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_subscription_uploads (
            id TEXT PRIMARY KEY, user_id TEXT NOT NULL, screenshot_hash TEXT NOT NULL UNIQUE,
            screenshot_data BYTEA NOT NULL, content_type TEXT NOT NULL,
            created DOUBLE PRECISION NOT NULL, delete_after DOUBLE PRECISION NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending', failure_reason TEXT NOT NULL DEFAULT '')""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_subscription_uploads_user ON app_subscription_uploads(user_id,created)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_subscription_payments_user ON app_subscription_payments(user_id,created)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_subscriptions_expiry ON app_subscriptions(expires_at)")
        # DUO board-game rooms and invitations; additive, preserving existing data.
        conn.execute("""CREATE TABLE IF NOT EXISTS app_game_duo_invites (
            id TEXT PRIMARY KEY, sender_id TEXT NOT NULL, receiver_id TEXT NOT NULL,
            game TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending',
            room_id TEXT, created DOUBLE PRECISION NOT NULL, responded DOUBLE PRECISION)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_game_duo_receiver ON app_game_duo_invites(receiver_id,status,created)")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_game_duo_rooms (
            id TEXT PRIMARY KEY, game TEXT NOT NULL, player_one TEXT NOT NULL,
            player_two TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'lobby',
            state_json TEXT NOT NULL DEFAULT '{}', version BIGINT NOT NULL DEFAULT 0,
            turn_user TEXT, updated DOUBLE PRECISION NOT NULL,
            winner_id TEXT, finished DOUBLE PRECISION)""")
        conn.execute("ALTER TABLE app_game_duo_rooms ADD COLUMN IF NOT EXISTS winner_id TEXT")
        conn.execute("ALTER TABLE app_game_duo_rooms ADD COLUMN IF NOT EXISTS finished DOUBLE PRECISION")
        conn.execute("""CREATE TABLE IF NOT EXISTS app_game_duo_queue (
            user_id TEXT PRIMARY KEY, game TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'waiting',
            opponent_id TEXT, room_id TEXT, created DOUBLE PRECISION NOT NULL, updated DOUBLE PRECISION)""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_app_game_duo_queue_match ON app_game_duo_queue(game,status,created)")


def create_backup_file(sqlite_path):
    """Create a native SQLite backup locally or a portable JSON ZIP from PostgreSQL."""
    if not postgres_enabled():
        import sqlite3
        fd, path = tempfile.mkstemp(prefix="maya-backup-", suffix=".sqlite3")
        os.close(fd)
        source = sqlite3.connect(sqlite_path)
        target = sqlite3.connect(path)
        try:
            source.backup(target)
        finally:
            source.close(); target.close()
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return path, "application/vnd.sqlite3", f"mayabandhan-backup-{stamp}.sqlite3"

    import psycopg
    fd, path = tempfile.mkstemp(prefix="maya-backup-", suffix=".zip")
    os.close(fd)
    try:
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
                manifest = {"format": "mayabandhan-postgres-json-v1", "tables": {}}
                for table in (*REQUIRED_TABLES, *OPTIONAL_BACKUP_TABLES):
                    rows = conn.execute(f'SELECT * FROM "{table}"').fetchall()
                    cols = [d.name for d in conn.execute(f'SELECT * FROM "{table}" LIMIT 0').description]
                    data = [dict(zip(cols, row)) for row in rows]
                    manifest["tables"][table] = len(data)
                    archive.writestr(f"{table}.json", json.dumps(data, ensure_ascii=False, default=str))
                archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        return path, "application/zip", f"mayabandhan-postgres-backup-{stamp}.zip"
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
