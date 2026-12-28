from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    return TestClient(app)


@pytest.mark.parametrize(
    "game,choice,required_key",
    [
        ("fairwheel", "spin", "segment"),
        ("fairpaan", 0, "pot_index"),
        ("faircups", 0, "ball_index"),
        ("fairbox", 4, "box"),
        ("fairdice", 6, "rolled"),
        ("fairlucky7", 0, "winning"),
        ("fairring", "throw", "caught"),
        ("fairbamboo", 0, "values"),
        ("fairchicken", 0, "chicken_cage"),
        ("fairpot", 0, "value"),
        ("faircowrie", 0, "side"),
        ("fairhand", "draw", "ticket_points"),
        ("fairhorse", 0, "winner"),
        ("fairfishing", "cast", "fish"),
        ("faircard", 0, "color"),
        ("fairlottery", 1, "number"),
    ],
)
def test_fair_mini_game_result_is_server_settled_once(client, game, choice, required_key):
    uid = "ci_fair_" + game
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Fair Game Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    match_id = "ci-match-" + game
    started = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": match_id, "game": game},
    )
    assert started.status_code == 200
    before = started.json()["points"]

    played = client.post(
        f"/api/quiz/{uid}/game/fair/play",
        json={"match_id": match_id, "game": game, "choice": choice},
    )
    assert played.status_code == 200
    data = played.json()
    assert data["ok"] is True
    assert required_key in data
    assert isinstance(data["awarded_points"], int)
    assert isinstance(data["points"], int)
    assert data["points"] >= before

    repeated = client.post(
        f"/api/quiz/{uid}/game/fair/play",
        json={"match_id": match_id, "game": game, "choice": choice},
    )
    assert repeated.status_code == 200
    assert repeated.json()["already_settled"] is True
    assert repeated.json()["awarded_points"] == data["awarded_points"]
    assert repeated.json()["points"] == data["points"]


def test_fair_mini_game_frontend_has_touch_buttons_and_loading_spinner():
    root = Path(__file__).resolve().parents[1]
    js = (root / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    html = (root / "app" / "static" / "index.html").read_text(encoding="utf-8")
    css = (root / "app" / "static" / "style.css").read_text(encoding="utf-8")
    for game in ("fairwheel", "fairpaan", "faircups", "fairbox", "fairdice", "fairlucky7", "fairring", "fairbamboo", "fairchicken", "fairpot", "faircowrie", "fairhand", "fairhorse", "fairfishing", "faircard", "fairlottery"):
        assert f'data-maya-game="{game}"' in html
    assert "/game/fair/play" in js
    assert "fairSpinner" in js
    assert "addEventListener('click'" in js  # native button click works for tap and mouse
    assert "touch-action:manipulation" in css
    assert "Noto+Sans+Bengali" in css
