from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def client(monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "require_user", lambda request, user_id: user_id)
    monkeypatch.setattr(main, "_quiz_subscription_tier", lambda c, user_id, now=None: "pro")
    return TestClient(app)


def test_maya_elite_free_games_share_one_three_play_daily_limit(client, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_quiz_subscription_tier", lambda c, user_id, now=None: "free")
    uid = "ci_game_daily_limit"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Daily Game Limit Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    games = ["ludo", "chess", "fairwheel"]
    for index, game in enumerate(games, 1):
        response = client.post(
            f"/api/quiz/{uid}/game/start",
            json={"match_id": f"ci-daily-game-{index}", "game": game},
        )
        assert response.status_code == 200
        assert response.json()["games_played_today"] == index
        assert response.json()["free_games_remaining"] == 3-index

    fourth = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": "ci-daily-game-4", "game": "fairnewflower"},
    )
    assert fourth.status_code == 402
    assert "3টি গেম খেলা শেষ" in fourth.json()["detail"]


def test_maya_elite_pro_subscribers_can_start_unlimited_games(client, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_quiz_subscription_tier", lambda c, user_id, now=None: "pro")
    uid = "ci_game_unlimited_subscription"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Unlimited Game Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    for index, game in enumerate(["ludo", "chess", "fairwheel", "fairnewflower", "carrom"], 1):
        response = client.post(
            f"/api/quiz/{uid}/game/start",
            json={"match_id": f"ci-unlimited-game-{index}", "game": game},
        )
        assert response.status_code == 200
        assert response.json()["unlimited_games"] is True


def test_maya_elite_normal_subscribers_have_thirty_daily_games(client, monkeypatch):
    import app.main as main
    monkeypatch.setattr(main, "_quiz_subscription_tier", lambda c, user_id, now=None: "normal")
    uid = "ci_game_normal_subscription"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Normal Game Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    for index in range(1, 31):
        response = client.post(
            f"/api/quiz/{uid}/game/start",
            json={"match_id": f"ci-normal-game-{index}", "game": "ludo"},
        )
        assert response.status_code == 200
        assert response.json()["unlimited_games"] is False
        assert response.json()["free_games_remaining"] == 30-index

    blocked = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": "ci-normal-game-31", "game": "chess"},
    )
    assert blocked.status_code == 402
    assert "30টি গেম খেলা শেষ" in blocked.json()["detail"]


def test_category_score_response_includes_normal_and_gold_buckets(client):
    uid = "ci_category_gold_breakdown"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Category Points Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    opened = client.get(f"/api/quiz/{uid}/category/logic_lab?language=en")
    assert opened.status_code == 200
    payload = opened.json()
    assert "normal_points" in payload and "gold_points" in payload
    assert payload["normal_points"] + payload["gold_points"] == payload["points"]

    question = payload["questions"][payload["next_index"]]
    answered = client.post(
        f"/api/quiz/{uid}/category/logic_lab/answer",
        json={"question_id": question["id"], "choice": 0,
              "cycle_id": payload["cycle_id"], "language": "en"},
    )
    assert answered.status_code == 200
    result = answered.json()
    assert result["normal_points"] + result["gold_points"] == result["points"]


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



QUICK_FAIR_GAMES = [
    "fairnewcolor", "fairnewhand", "fairnewfruit", "fairnewwhiteball",
    "fairnewsmallbig", "fairnewdoor", "fairnewpond", "fairnewnest",
    "fairnewstop", "fairnewsunrise", "fairnewmoon", "fairnewbird",
    "fairnewletter", "fairnewrooster", "fairnewboat", "fairnewrice",
    "fairnewleaf", "fairnewrain", "fairnewclock", "fairnewkey",
    "fairnewshadow", "fairnewrhythm", "fairnewmoonlady", "fairnewflower",
    "fairnewdoll", "fairnewshell", "fairnewcloud", "fairnewpath",
    "fairnewpeak", "fairnewcarpet",
]


@pytest.mark.parametrize("game", QUICK_FAIR_GAMES)
def test_three_cage_fair_game_hides_server_plan_and_settles_correct_choice_once(client, game):
    uid = "ci_quick_" + game
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Quick Fair Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200

    match_id = "ci-quick-match-" + game
    started = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": match_id, "game": game},
    )
    assert started.status_code == 200
    data = started.json()
    assert data["started"] is True
    assert "winning_choice" not in data
    scene = data["fair_scene"]
    initial = scene["initial_cage"]
    order = scene["final_order"]
    assert initial in (0, 1, 2)
    assert sorted(order) == [0, 1, 2]
    correct_choice = order.index(initial)

    played = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": game, "choice": correct_choice},
    )
    assert played.status_code == 200
    result = played.json()
    assert result["result"] == "win"
    assert result["winning_choice"] == correct_choice
    assert result["awarded_points"] > 0

    repeated = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": game, "choice": (correct_choice + 1) % 3},
    )
    assert repeated.status_code == 200
    assert repeated.json()["already_settled"] is True
    assert repeated.json()["awarded_points"] == result["awarded_points"]
    assert repeated.json()["points"] == result["points"]


def test_three_cage_fair_game_wrong_choice_awards_zero(client):
    uid = "ci_quick_wrong_choice"
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Quick Fair Wrong Choice Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200
    match_id = "ci-quick-wrong-choice"
    started = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": match_id, "game": "fairnewflower"},
    )
    assert started.status_code == 200
    scene = started.json()["fair_scene"]
    correct_choice = scene["final_order"].index(scene["initial_cage"])
    wrong_choice = (correct_choice + 1) % 3

    result = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewflower", "choice": wrong_choice},
    )
    assert result.status_code == 200
    assert result.json()["result"] == "loss"
    assert result.json()["awarded_points"] == 0


@pytest.mark.parametrize("choice", [True, False, -1, 3, "1", None])
def test_three_cage_fair_game_rejects_invalid_choice_without_consuming_match(client, choice):
    uid = "ci_quick_invalid_" + str(choice).replace("-", "m")
    setup = client.post("/api/setup", json={
        "user_id": uid, "name": "Invalid Choice Test", "mode": "friend",
        "character_id": 0, "adult": False,
    })
    assert setup.status_code == 200
    match_id = "ci-quick-invalid-" + str(choice).replace("-", "m")
    started = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": match_id, "game": "fairnewflower"},
    )
    assert started.status_code == 200

    invalid = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewflower", "choice": choice},
    )
    assert invalid.status_code == 400

    scene = started.json()["fair_scene"]
    correct_choice = scene["final_order"].index(scene["initial_cage"])
    valid = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewflower", "choice": correct_choice},
    )
    assert valid.status_code == 200
    assert valid.json()["result"] == "win"
    assert valid.json()["awarded_points"] > 0


def test_three_cage_fair_game_rejects_game_mismatch_and_other_user(client):
    uid = "ci_quick_isolation_owner"
    other_uid = "ci_quick_isolation_other"
    for user_id in (uid, other_uid):
        setup = client.post("/api/setup", json={
            "user_id": user_id, "name": "Session Isolation Test", "mode": "friend",
            "character_id": 0, "adult": False,
        })
        assert setup.status_code == 200

    match_id = "ci-quick-isolation-match"
    started = client.post(
        f"/api/quiz/{uid}/game/start",
        json={"match_id": match_id, "game": "fairnewflower"},
    )
    assert started.status_code == 200

    mismatch = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewbird", "choice": 0},
    )
    assert mismatch.status_code == 404

    other_user = client.post(
        f"/api/quiz/{other_uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewflower", "choice": 0},
    )
    assert other_user.status_code == 404

    scene = started.json()["fair_scene"]
    correct_choice = scene["final_order"].index(scene["initial_cage"])
    owner_result = client.post(
        f"/api/quiz/{uid}/game/fair/quick-play",
        json={"match_id": match_id, "game": "fairnewflower", "choice": correct_choice},
    )
    assert owner_result.status_code == 200
    assert owner_result.json()["result"] == "win"
