import sqlite3

from app.main import _ensure_quiz_schema, _quiz_round_question_ids


def test_global_quiz_round_is_stable_and_respects_ten_day_cooldown():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)

    start = 1_800_000_000
    first = _quiz_round_question_ids(conn, 100, now=start)
    assert len(first) == 5
    assert _quiz_round_question_ids(conn, 100, now=start + 30) == first

    used = set(first)
    for offset in range(1, 4):
        ids = _quiz_round_question_ids(conn, 100 + offset, now=start + offset * 600)
        assert len(ids) == 5
        assert not used.intersection(ids)
        used.update(ids)

    # The bundled multilingual bank is large enough for ten days of five-question rounds.
    assert conn.execute("SELECT COUNT(*) FROM quiz_questions WHERE active=1").fetchone()[0] >= 7200

    # Once ten days have elapsed, the first used questions become eligible again.
    recycled = _quiz_round_question_ids(conn, 300, now=start + 10 * 86400 + 4 * 600)
    assert len(recycled) == 5
    conn.close()


def test_seed_answer_positions_are_not_always_first():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    _ensure_quiz_schema(conn)
    positions = {
        row["correct_index"]
        for row in conn.execute("SELECT correct_index FROM quiz_questions WHERE id LIKE 'q%'").fetchall()
    }
    assert positions == {0, 1, 2, 3}
    conn.close()


def test_quiz_import_validation_and_duplicate_fingerprint():
    from app.main import _quiz_prepare_import_record

    question = {
        "category": "romance",
        "text_bn": "কেউ তোমার কথা মনে রাখলে কী বোঝায়?",
        "text_hi": "कोई तुम्हारी बात याद रखे तो इसका क्या अर्थ है?",
        "text_en": "What does it mean when someone remembers your words?",
        "options_bn": ["সে মনোযোগ দেয়", "সে বিরক্ত", "সে ভুলেছে", "কিছুই নয়"],
        "options_hi": ["वह ध्यान देता है", "वह परेशान है", "वह भूल गया", "कुछ नहीं"],
        "options_en": ["They pay attention", "They are annoyed", "They forgot", "Nothing"],
        "correct_index": 0,
    }
    first = _quiz_prepare_import_record(question)
    second = _quiz_prepare_import_record({**question, "text_en": "  WHAT DOES IT MEAN WHEN SOMEONE REMEMBERS YOUR WORDS? "})
    assert first[-1] == second[-1]
    assert first[0] == second[0]

    invalid = {**question, "options_en": ["Same", "Same", "Different", "Other"]}
    try:
        _quiz_prepare_import_record(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate answer options must be rejected")
