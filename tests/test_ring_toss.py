from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_ring_toss_is_registered_and_touch_controlled():
    source = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert "ringtoss:'RING TOSS'" in source
    assert "ringtoss:ringtoss" in source
    assert 'data-maya-game="ringtoss"' in page
    assert "pointerdown" in source and "pointermove" in source and "pointerup" in source
    assert "requestAnimationFrame(tick)" in source
    assert "launch(ring.x-p.x,p.y-ring.y)" in source


def test_ring_toss_server_validates_five_rounds_and_shared_points():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    assert "'ringtoss'" in source
    assert "/game/ringtoss/round" in source
    assert "/game/ringtoss/finish" in source
    assert "Complete all five throws first" in source
    assert "requested=hit_points if hits>=3 else -50" in source
    assert "quiz_monthly_scores" in source
