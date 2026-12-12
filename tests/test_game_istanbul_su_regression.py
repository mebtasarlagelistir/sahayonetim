"""
İstanbul ve Su (2025-2026) regresyon testi.

tests/fixtures/istanbul_su_2tg.json, 2. TG etkinliğinin 38 tamamlanmış maçını
ve oyun paketine geçmeden önceki kodun ürettiği skor/SP/sıralamayı içerir
(scripts/golden_istanbul_su.py). Oyun paketi aynı sonucu vermelidir.

Çalıştırma: python -m pytest tests/test_game_istanbul_su_regression.py -q
"""

import copy
import json
from pathlib import Path

import pytest

from src.core.games import LEGACY_GAME_ID, game_id_from_event_data, get_game

FIXTURE = Path(__file__).parent / "fixtures" / "istanbul_su_2tg.json"


@pytest.fixture(scope="module")
def golden():
    with open(FIXTURE, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def game():
    return get_game(LEGACY_GAME_ID)


def test_event_without_game_is_legacy():
    assert game_id_from_event_data({}) == LEGACY_GAME_ID
    assert game_id_from_event_data({"season": "2025-2026"}) == LEGACY_GAME_ID
    assert game_id_from_event_data({"game": "bilinmeyen"}) == LEGACY_GAME_ID


def test_scores_and_sp_unchanged(golden, game):
    assert len(golden["matches"]) == 38
    for m, exp in zip(golden["matches"], golden["expected"]["per_match"]):
        calc = game.calculate_match(m["scoring_data"])
        assert calc["red"] == exp["red"], (m["match_type"], m["match_number"])
        assert calc["blue"] == exp["blue"], (m["match_type"], m["match_number"])
        assert (calc["red"]["total_score"], calc["blue"]["total_score"]) == (m["red_score"], m["blue_score"])
        rp = game.calculate_ranking_points(
            m["match_type"], calc["red"]["total_score"], calc["blue"]["total_score"],
            m["scoring_data"], m["red_alliance"], m["blue_alliance"],
        )
        assert rp == exp["ranking_points"]


def _qual_matches(golden, with_stored_rp=True):
    out = []
    for m in golden["matches"]:
        if m["match_type"] != "qualification":
            continue
        q = copy.deepcopy(m)
        if with_stored_rp:
            q["scoring_data"]["ranking_points"] = m["stored_ranking_points"]
        out.append(q)
    return out


def test_rankings_unchanged(golden, game):
    rankings = game.rank_teams(_qual_matches(golden))
    assert json.loads(json.dumps(rankings)) == golden["expected"]["rankings"]


def test_rankings_when_sp_missing(golden, game):
    """Kayıtlı SP yoksa ensure_ranking_points aynı sıralamayı üretmeli."""
    matches = _qual_matches(golden, with_stored_rp=False)
    game.ensure_ranking_points(matches)
    rankings = game.rank_teams(matches)
    assert [(r["team"], r["total_sp"]) for r in rankings] == [
        (r["team"], r["total_sp"]) for r in golden["expected"]["rankings"]
    ]


def test_playoff_winner_is_score_only(game):
    assert game.playoff_winner(10, 5, {}) == "red"
    assert game.playoff_winner(5, 10, {}) == "blue"
    assert game.playoff_winner(7, 7, {}) is None
