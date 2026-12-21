"""The V1 checks take their rule from the game: each one can be changed or switched off
from the game's own description, and a level left through a warp may end on a
``Screen/LevelEnd``."""
import pandas as pd

from videogames_utils.events.game import Game
from videogames_utils.events.validation import Report, check_invariants

N = 100


def game(**fields):
    base = dict(task="t", name="T", game_id="T-Nes", frame_rate=60.0, vocabulary=(),
                generate=lambda *a, **k: None, outcome=lambda *a, **k: "cleared")
    base.update(fields)
    return Game(**base)


def events(*rows):
    """Rows ``(trial_type, frame_start, frame_stop)`` over a whole-repetition gameplay screen,
    unless the rows carry their own Screen rows."""
    rows = list(rows)
    if not any(r[0].startswith("Screen/") for r in rows):
        rows.append(("Screen/Gameplay", 0, N - 1))
    return pd.DataFrame(rows, columns=["trial_type", "frame_start", "frame_stop"])


def findings(g, table, outcome=None, **variables):
    report = Report()
    repvars = {"actions": ["A"], "A": [0] * N}
    repvars.update(variables)
    check_invariants(table, repvars, g, {"Outcome": outcome}, "rep", report)
    return [f.check for f in report.findings]


def test_a_cleared_repetition_ends_on_the_level_end_or_on_a_warp():
    def outcome_findings(outcome, *rows):
        return [f for f in findings(game(), events(*rows), outcome=outcome) if "repetition" in f]

    assert outcome_findings("cleared") == ["cleared repetition without LevelCompleted or LevelExited/Warp"]
    assert outcome_findings("cleared", ("LevelCompleted", 90, 90)) == []
    assert outcome_findings("cleared", ("LevelExited/Warp", 90, 90)) == []
    assert outcome_findings("interrupted") == []
    assert outcome_findings("failed", ("LevelCompleted", 90, 90)) == ["failed repetition with LevelCompleted"]


def test_lives_check_follows_the_game():
    lives = [2] * 50 + [3] * 50
    assert "LifeGained disagrees with the lives counter" in findings(game(), events(), lives=lives)
    assert findings(game(), events(("LifeGained", 50, 50)), lives=lives) == []
    assert findings(game(lives_var=None), events(), lives=lives) == []
    assert findings(game(lives_var="extra"), events(), lives=lives) == []


def test_coin_check_follows_the_game():
    coins = [0] * 50 + [1] * 50
    assert findings(game(), events(), coins=coins) == []
    assert findings(game(coin_var="coins"), events(), coins=coins) == [
        "coin count disagrees with the coin counter"]
    assert findings(game(coin_var="coins"), events(("ItemCollected/Coin", 50, 50)), coins=coins) == []


def test_timer_check_follows_the_game():
    star = [0] * 20 + [5] * 30 + [0] * 50
    g = game(state_timers=(("star_timer", "PlayerState/Star"),))
    assert findings(game(), events(), star_timer=star) == []
    assert findings(g, events(), star_timer=star) == ["PlayerState/Star rows disagree with star_timer"]
    assert findings(g, events(("PlayerState/Star", 20, 49)), star_timer=star) == []


def test_form_check_follows_the_game():
    form = [0] * 40 + [1] * 60
    g = game(form_states=frozenset({"PlayerState/Small", "PlayerState/Big"}), form_var="form")
    assert findings(game(), events(), form=form) == []
    assert "PlayerState form rows disagree with the form variable" in findings(g, events(), form=form)
    assert findings(g, events(("PlayerState/Small", 0, 39), ("PlayerState/Big", 40, 99)), form=form) == []


def test_level_end_screen_after_completion_or_exit():
    end = [("Screen/Gameplay", 0, 59), ("Screen/LevelEnd", 60, 99)]
    assert findings(game(), events(("LevelCompleted", 60, 60), *end)) == []
    assert findings(game(), events(("LevelExited/Warp", 55, 55), *end)) == []
    assert findings(game(), events(("LevelExited/Warp", 55, 55))) == []
    assert findings(game(), events(*end)) == ["Screen/LevelEnd and LevelCompleted disagree"]
    assert findings(game(), events(("LevelCompleted", 60, 60))) == [
        "Screen/LevelEnd and LevelCompleted disagree"]
    assert findings(game(), events(("LevelCompleted", 30, 30), *end)) == [
        "LevelCompleted outside its Screen/LevelEnd"]


def test_level_completed_may_lead_its_screen_by_what_the_game_says():
    table = events(("Screen/Gameplay", 0, 79), ("Screen/LevelEnd", 80, N - 1), ("LevelCompleted", 60, 60))
    assert findings(game(), table) == ["LevelCompleted outside its Screen/LevelEnd"]
    assert findings(game(completion_lead=30), table) == []
    assert findings(game(completion_lead=10), table) == ["LevelCompleted outside its Screen/LevelEnd"]
