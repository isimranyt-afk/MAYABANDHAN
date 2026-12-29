from app.database import _rewrite_sql


def test_replace_learned_match_uses_conflict_update_and_table_mapping():
    sql, params = _rewrite_sql(
        "INSERT OR REPLACE INTO learned_match(question,qa_key) VALUES(?,?)",
        ("hello", "hello"),
    )
    assert "INSERT INTO app_learned_match" in sql
    assert "ON CONFLICT (question) DO UPDATE SET qa_key=EXCLUDED.qa_key" in sql
    assert "%s" in sql
    assert params == ("hello", "hello")


def test_ignore_on_non_unique_feature_table_remains_plain_insert():
    sql, _ = _rewrite_sql(
        "INSERT OR IGNORE INTO qa_features(feature,qa_key) VALUES(?,?)",
        ("hello", "hello"),
    )
    assert sql.startswith("INSERT INTO app_qa_features")
    assert "ON CONFLICT" not in sql


def test_multilingual_rotation_uses_explicit_identity():
    sql, _ = _rewrite_sql(
        "SELECT rowid,answer FROM multilingual_qa WHERE language=? AND key=? GROUP BY answer ORDER BY rowid",
        ("bn", "hello"),
    )
    assert "MIN(id) AS rowid" in sql
    assert "FROM app_multilingual_qa" in sql
    assert "GROUP BY answer ORDER BY MIN(id)" in sql


def test_case_insensitive_sort_is_postgres_compatible():
    sql, _ = _rewrite_sql(
        "SELECT u.name FROM users u ORDER BY u.name COLLATE NOCASE",
        (),
    )
    assert "FROM app_users" in sql
    assert "ORDER BY lower(u.name)" in sql\n\n\ndef test_unqualified_nocase_sort_is_postgres_compatible():\n    sql, _ = _rewrite_sql(\n        "SELECT question FROM ai_category_custom_qa ORDER BY created DESC, question COLLATE NOCASE",\n        (),\n    )\n    assert "FROM app_ai_category_custom_qa" in sql\n    assert "question COLLATE NOCASE" not in sql\n    assert "lower(question)" in sql


def test_optional_legacy_catalog_checks_are_empty_on_neon():
    sql, params = _rewrite_sql(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        ("legacy_translations",),
    )
    assert sql is None
    assert params == ("legacy_translations",)


def test_subscription_uploads_map_to_persistent_neon_table():
    sql, params = _rewrite_sql(
        "INSERT INTO subscription_uploads(id,user_id,screenshot_data) VALUES(?,?,?)",
        ("upload", "user", b"image-bytes"),
    )
    assert "INSERT INTO app_subscription_uploads" in sql
    assert "%s" in sql
    assert params == ("upload", "user", b"image-bytes")


def test_duo_tables_are_created_by_additive_neon_migration_not_preflight():
    from app.database import REQUIRED_TABLES, TABLES

    assert TABLES["game_duo_invites"] not in REQUIRED_TABLES
    assert TABLES["game_duo_rooms"] not in REQUIRED_TABLES
