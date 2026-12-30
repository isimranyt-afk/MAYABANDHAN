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
    assert "quickSceneMarkup" in js
    assert "quick-choice-reveal" in js


def test_new_fair_game_results_are_server_authoritative():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    ast.parse(source)
    assert "/game/fair/quick-play" in source
    assert "def _build_quick_game_challenge(game: str)" in source
    assert "'winning_choice':winning_choice" in source
    assert "'result':'win' if won else 'loss'" in source
    assert "plan={**challenge,'initial_cage':initial,'final_order':order}" in source
    assert "'awarded_points':awarded,'points':new_total" in source
    for key in GAME_KEYS:
        assert f"'fairnew{key}'" in source


def test_new_games_keep_three_choices_and_expected_point_values():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    assert "QUICK_GAME_DEFS" in js
    assert "options:{bn:" in js and ",hi:" in js and ",en:" in js
    assert "fetch(path" in js
    assert "game/fair/quick-play" in js


def test_fair_games_never_fall_back_to_ludo_and_each_quick_game_uses_fair_renderer():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    render = js[js.index("function renderGame()"):js.index("function status(t)")]
    assert "if(QUICK_GAME_DEFS[gameKey]){fairMiniGame();return;}" in render
    assert "const renderer=renderers[gameKey]" in render
    assert "||ludo" not in render
    for key in ["fairnewshadow", "fairnewrhythm", "fairnewmoonlady", "fairnewflower",
                "fairnewdoll", "fairnewshell", "fairnewcloud", "fairnewpath",
                "fairnewpeak", "fairnewcarpet"]:
        assert key in js
        assert f'data-maya-game="{key}"' in page


def test_quick_game_reveals_server_winner_after_one_choice_and_disables_inputs():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    assert "async function animateQuickChallenge(d,pick,lang)" in js
    assert "await animateFairGameAction(d,pick,lang)" in js
    assert "setBusy(true)" in js
    assert "game/fair/quick-play" in js
    assert "showResult(d)" in js


def test_ten_additional_games_are_server_allowed_and_scored():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    for key in ["fairnewshadow", "fairnewrhythm", "fairnewmoonlady", "fairnewflower",
                "fairnewdoll", "fairnewshell", "fairnewcloud", "fairnewpath",
                "fairnewpeak", "fairnewcarpet"]:
        assert f"'{key}'" in source


def test_quick_scene_markup_does_not_depend_on_fairminigame_local_helpers():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    helper = js[js.index("function quickSceneMarkup("):js.index("function fairMiniGame()")]
    assert "picks(" not in helper
    assert "options.map((option,index)" in helper
    assert "data-fair-choice=" in helper


def test_quick_fair_games_render_full_body_host_table_and_three_cages():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "fair-human-stage.css").read_text(encoding="utf-8")
    helper = js[js.index("function quickSceneMarkup("):js.index("function fairMiniGame()")]
    assert "fair-human-body" in helper
    assert 'viewBox="0 0 220 360"' in helper
    assert "fair-human-table" in helper
    assert "fair-human-costume-prop" in helper
    assert "options.map((option,index)" in helper
    assert "fair-actor-performing" in js
    assert "fair-human-stage.css?v=9" in page
    assert "human-wave" in css and "cage-intro-shuffle" in css


def test_each_fair_game_has_a_distinct_host_persona_and_costume():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "fair-human-stage.css").read_text(encoding="utf-8")
    helper = js[js.index("function quickSceneMarkup("):js.index("function fairMiniGame()")]
    assert "const personas={" in helper
    assert helper.count("fairnew") >= 30
    assert "fair-human-costume-prop" in helper
    assert "--host-shirt:" in helper and "--host-pants:" in helper
    assert "var(--host-shirt)" in css and "var(--host-pants)" in css


def test_three_cage_games_prepare_hidden_object_and_shuffle_before_choice():
    source = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    assert "response['fair_scene']" in source
    assert "'prompt':plan.get('prompt',''),'options':plan.get('options',[])" in source
    assert "'winning_choice' not in response['fair_scene']" in source
    assert "const plan=fairScenePlan" not in js
    assert "QUICK_GAME_DEFS[gameKey]" in js
    assert "fair-human-stage.css?v=9" in (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")


def test_all_thirty_fair_games_render_distinct_full_body_host_art():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    assert "const hostLooks=[" in js
    assert "const hostIndex=Math.max(0,Object.keys(personas).indexOf(key))" in js
    assert "const hostShirt=" in js
    assert "const hostAccessory=" in js
    assert "const hostArt='<svg class=" in js
    assert "hostIndex+1" in js


def test_fair_cage_shuffle_visibly_moves_each_cage_between_slots():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "fair-human-stage.css").read_text(encoding="utf-8")
    assert "QUICK_CHALLENGE_MOTION" in js
    assert "function animateQuickChallenge(d,pick,lang)" in js
    assert "await animateFairGameAction(d,pick,lang)" in js
    assert "fair-actor-performing" in css


def test_every_fair_game_has_its_own_full_body_character_action():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "fair-human-stage.css").read_text(encoding="utf-8")
    keys = [
        "fairnewcolor", "fairnewhand", "fairnewfruit", "fairnewwhiteball",
        "fairnewsmallbig", "fairnewdoor", "fairnewpond", "fairnewnest",
        "fairnewstop", "fairnewsunrise", "fairnewmoon", "fairnewbird",
        "fairnewletter", "fairnewrooster", "fairnewboat", "fairnewrice",
        "fairnewleaf", "fairnewrain", "fairnewclock", "fairnewkey",
        "fairnewshadow", "fairnewrhythm", "fairnewmoonlady", "fairnewflower",
        "fairnewdoll", "fairnewshell", "fairnewcloud", "fairnewpath",
        "fairnewpeak", "fairnewcarpet", "fairwheel", "fairpaan", "faircups",
        "fairbox", "fairdice", "fairlucky7", "fairring", "fairbamboo",
        "fairchicken", "faircowrie", "fairhand", "fairhorse", "fairfishing",
        "faircard", "fairlottery", "ludo", "solguti", "chess", "snakes", "carrom",
    ]
    for key in keys:
        assert f"{key}:{{verb:" in js
    assert "function animateFairGameAction(d,pick,lang)" in js
    assert "fairActorStageMarkup(gameKey,lang,title)" in js
    assert "await animateFairGameAction(d,pick,lang)" in js
    assert "fair-actor-stage" in css
    assert "fair-actor-person" in css
    assert "fair-actor-prop" in css


def test_pot_break_keeps_its_own_full_body_smash_animation():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    css = (ROOT / "app" / "static" / "fair-human-stage.css").read_text(encoding="utf-8")
    assert "async function animatePotBreak(data,pick,lang)" in js
    assert "pot-break-running" in css
    assert "pot-break-swing" in css
    assert "pot-break-smashed" in css


def test_classic_board_games_have_character_actions_on_player_moves():
    js = (ROOT / "app" / "static" / "maya-games.js").read_text(encoding="utf-8")
    for key in ("ludo", "solguti", "chess", "snakes", "carrom"):
        assert f"{key}:{{verb:" in js
    assert "fairActorStageMarkup(gameKey,lang,titles[gameKey][lang])" in js
    assert "animateFairGameAction({},0,lang)" in js
    assert "if(gameKey==='carrom')$('#carromCanvas')?.addEventListener('pointerup',trigger)" in js
