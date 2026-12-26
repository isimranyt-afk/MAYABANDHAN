#!/usr/bin/env python3
"""Import legacy Mayabandhan datasets into the app's SQLite database.

Run from the repository root:
  python scripts/import_legacy_data.py --archive-dir /path/to/duo_backup --db data/maya.db

This migration deliberately excludes Telegram identity, token, pin, and log data.
It is idempotent: repeated runs replace cache rows and preserve existing user data.
"""
import argparse
import json
import sqlite3
from pathlib import Path

def read_json(path):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        value = json.load(f)
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} must contain a JSON object")
    return value

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive-dir", required=True, type=Path)
    parser.add_argument("--db", required=True, type=Path)
    args = parser.parse_args()
    root = args.archive_dir
    if not root.is_dir():
        raise SystemExit(f"Archive directory not found: {root}")
    args.db.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(args.db)
    try:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS legacy_translations (
          cache_key TEXT PRIMARY KEY, payload TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS legacy_profile_translations (
          cache_key TEXT PRIMARY KEY, translation TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS legacy_ai_cache (
          cache_key TEXT PRIMARY KEY, answer TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS legacy_i18n_cache (
          cache_key TEXT PRIMARY KEY, translation TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS legacy_smart_q (
          id INTEGER PRIMARY KEY, question TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS legacy_smart_t (
          feature TEXT NOT NULL, question_id INTEGER NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_legacy_smart_t_feature
          ON legacy_smart_t(feature);
        CREATE TABLE IF NOT EXISTS legacy_smart_df (
          feature TEXT PRIMARY KEY, document_frequency INTEGER NOT NULL
        );
        """)
        datasets = [
          ("trans_multi.json", "legacy_translations", "payload", True),
          ("profile_tr.json", "legacy_profile_translations", "translation", False),
          ("ai_cache.json", "legacy_ai_cache", "answer", False),
          ("i18n_cache.json", "legacy_i18n_cache", "translation", False),
        ]
        counts = {}
        for filename, table, value_col, encode in datasets:
            rows = read_json(root / filename)
            con.executemany(
              f"INSERT OR REPLACE INTO {table}(cache_key,{value_col}) VALUES(?,?)",
              [(str(k), json.dumps(v, ensure_ascii=False, separators=(",", ":")) if encode else str(v))
               for k, v in rows.items()]
            )
            counts[filename] = len(rows)

        smart_path = root / "smart.db"
        if smart_path.exists():
            src = sqlite3.connect(f"file:{smart_path.resolve()}?mode=ro", uri=True)
            try:
                q = src.execute("SELECT id,k FROM q").fetchall()
                t = src.execute("SELECT f,q FROM t").fetchall()
                df = src.execute("SELECT f,n FROM df").fetchall()
            finally:
                src.close()
            con.executemany("INSERT OR REPLACE INTO legacy_smart_q(id,question) VALUES(?,?)", q)
            con.execute("DELETE FROM legacy_smart_t")
            con.executemany("INSERT INTO legacy_smart_t(feature,question_id) VALUES(?,?)", t)
            con.executemany("INSERT OR REPLACE INTO legacy_smart_df(feature,document_frequency) VALUES(?,?)", df)
            counts["smart.db.q"] = len(q)
            counts["smart.db.t"] = len(t)
            counts["smart.db.df"] = len(df)

            # Feed the imported legacy feature index into the live matcher,
            # but only for question keys that exist in the app's QA table.
            qa_exists = con.execute(
              "SELECT 1 FROM sqlite_master WHERE type='table' AND name='qa'"
            ).fetchone()
            if qa_exists:
                con.executescript("""
                CREATE TABLE IF NOT EXISTS qa_features (
                  feature TEXT NOT NULL, qa_key TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_qa_features_feature
                  ON qa_features(feature);
                CREATE TABLE IF NOT EXISTS qa_feature_df (
                  feature TEXT PRIMARY KEY, n INTEGER NOT NULL
                );
                """)
                cur = con.execute("""
                  INSERT OR IGNORE INTO qa_features(feature,qa_key)
                  SELECT t.feature,q.question
                  FROM legacy_smart_t t
                  JOIN legacy_smart_q q ON q.id=t.question_id
                  JOIN qa ON qa.key=q.question
                """)
                counts["smart.db.matcher_features_added"] = cur.rowcount
                con.execute("""
                  INSERT OR REPLACE INTO qa_feature_df(feature,n)
                  SELECT feature,count(*) FROM qa_features GROUP BY feature
                """)

        con.commit()
        print(json.dumps({"ok": True, "imported": counts}, ensure_ascii=False, indent=2))
    finally:
        con.close()

if __name__ == "__main__":
    main()
