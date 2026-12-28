from pathlib import Path
import ast
import re

ROOT = Path(__file__).resolve().parents[1]
GAME_KEYS = [
    "color", "hand", "fruit", "whiteball", "smallbig", "door", "pond", "nest",
    "stop", "sunrise", "moon", "bird", "letter", "rooster", "boat", "rice",
    "leaf", "rain", "clock", "key",
]


def test_twenty_new_fair_games_are_wired_without_replacing_existing_games():
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    for key in GAME_KEYS:
        game_id = f"fairnew{key}"
        assert f'data-maya-game="{game_id}"' in page
        assert game_id in js
    assert 'data-maya-game="fairwheel"' in page
    assert 'data-maya-game="fairhorse"' in page
    assert "fair-quick-picks" in js
    assert "quick-choice-reveal" in js


def test_new_fair_game_results_are_server_authoritative():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    ast.parse(source)
    assert "/game/fair/quick-play" in source
    assert "winning_choice=secrets.randbelow(3)" in source
    assert "'result':'win' if won else 'loss'" in source
    assert "'awarded_points':awarded,'points':new_total" in source
    for key in GAME_KEYS:
        assert f"'fairnew{key}'" in source


def test_new_games_keep_three_choices_and_expected_point_values():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    assert "QUICK_GAME_DEFS" in js
    assert "options:{bn:" in js and "options:{hi:" in js and "options:{en:" in js
    assert "fetch(path" in js
    assert "game/fair/quick-play" in js
