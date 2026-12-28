from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_fairground_games_replace_old_nonresponsive_ring_toss_tile():
    source = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    for game in ("fairwheel", "fairpaan", "faircups", "fairbox", "fairdice"):
        assert f'data-maya-game="{game}"' in page
    assert "function fairMiniGame()" in source
    assert "/game/fair/play" in source
    assert 'data-maya-game="ringtoss"' not in page


def test_ring_toss_server_validates_five_rounds_and_shared_points():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert "'ringtoss'" in source
    assert "/game/ringtoss/round" in source
    assert "/game/ringtoss/finish" in source
    assert "Complete all five throws first" in source
    assert "requested=hit_points if hits>=3 else -50" in source
    assert "quiz_monthly_scores" in source
