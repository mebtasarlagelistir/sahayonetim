"""
Geri Dönüştür (2026-2027) puan, SP, sıralama ve play-off testleri.

Değerler GERİ DÖNÜŞTÜR OYUN KILAVUZU'nun 12.12.2026 metninden (2.4.1.3, 5.1, 5.2).
Çalıştırma: python -m pytest tests/test_geri_donustur_scoring.py -q
"""

import pytest

from src.core.games import CURRENT_GAME_ID, get_game
from src.core.games.geri_donustur import OPEN_QUESTIONS, GeriDonusturGame


@pytest.fixture
def game():
    g = get_game(CURRENT_GAME_ID)
    assert isinstance(g, GeriDonusturGame)
    return g


def score(game, red=None, blue=None):
    return game.calculate_match({"red": red or {}, "blue": blue or {}})


# ----------------------------------------------------------------- puanlar
def test_guide_example_17_points(game):
    """Kılavuz 2.3: ayrılma 4 + OKS park 4 + SKS park 4 + ATM'de 5 şişe 5 = 17."""
    red = {"auto_leave_r1": True, "auto_park_r1": True, "teleop_park_r1": True, "atm_bottles": 5}
    assert score(game, red)["red"]["total_score"] == 17


def test_point_values(game):
    red = {"auto_gdt": 3, "teleop_gdt": 4, "pota_balls": 1, "auto_leave_r1": True, "auto_leave_r2": True}
    s = score(game, red)["red"]
    assert s["breakdown"]["autonomous"] == {"leave": 8, "park": 0, "gdt": 12}
    assert s["breakdown"]["teleop"] == {"gdt": 8, "touch_gdt": 0, "atm": 0, "pota": 10, "park": 0}
    assert s["total_score"] == 8 + 12 + 8 + 10


def test_auto_park_requires_leave(game):
    s = score(game, {"auto_park_r1": True})["red"]
    assert s["breakdown"]["autonomous"]["park"] == 0
    assert any("ayrılma" in w for w in s["extras"]["warnings"])


def test_controller_touch_erases_robot_auto_points(game):
    red = {"auto_leave_r1": True, "auto_park_r1": True, "auto_leave_r2": True,
           "auto_controller_touch_r1": True, "auto_gdt": 2}
    s = score(game, red)["red"]
    assert s["breakdown"]["autonomous"] == {"leave": 4, "park": 0, "gdt": 8}


def test_penalties_go_to_opponent(game):
    red = {"pen_field_exit": 1, "pen_protected_zone": 2, "yellow_card": 1, "pen_human": 1,
           "pen_auto_early_ball": 1, "pen_auto_midline": 2, "pen_opp_atm": 1}
    s = score(game, red)
    assert s["blue"]["received_from_penalties"] == 5 * (1 + 2 + 1 + 1 + 1 + 2) + 10
    assert s["blue"]["total_score"] == 50
    assert s["red"]["total_score"] == 0
    assert s["red"]["penalty_total"] == 50


def test_wrong_colour_bottle_goes_to_owner_not_penalty(game):
    s = score(game, red={"opp_color_bottles": 3})
    assert s["blue"]["received_from_opponent_actions"] == 3
    assert s["blue"]["received_from_penalties"] == 0
    assert s["blue"]["extras"]["score_without_penalties"] == 3


def test_red_card_does_not_zero_alliance(game):
    s = score(game, {"red_card_r1": True, "teleop_gdt": 5})["red"]
    assert s["total_score"] == 10
    assert s["disqualified"] is False


@pytest.mark.parametrize("bottles,balls", [(4, 0), (5, 1), (9, 1), (10, 2), (39, 7), (40, 8), (60, 8)])
def test_ball_allowance(game, bottles, balls):
    assert game.ball_allowance(bottles) == balls


def test_ball_allowance_counts_auto_and_teleop(game):
    s = score(game, {"auto_gdt": 3, "teleop_gdt": 2})["red"]
    assert s["extras"]["ball_allowance"] == 1


def test_auto_bonus_ball_is_open_question_default_off(game):
    assert OPEN_QUESTIONS["auto_bonus_gives_ball"] is False
    assert game.ball_allowance(5, auto_gdt=5) == 1


def test_controller_touch_bottles_count_as_teleop(game):
    """Kumandasına dokunulan robotun OKS şişeleri SKS şişesi sayılır (+2), OKS bonusuna girmez."""
    red = {"auto_controller_touch_r1": True, "auto_leave_r1": True, "auto_gdt": 3, "auto_touch_gdt": 2}
    s = score(game, red)["red"]
    assert s["autonomous_total"] == 12                      # yalnız temiz 3 şişe; ayrılma silindi
    assert s["breakdown"]["teleop"]["touch_gdt"] == 4 and s["teleop_total"] == 4
    assert s["total_score"] == 16
    assert s["extras"]["total_gdt"] == 5 and s["extras"]["ball_allowance"] == 1
    assert not s["extras"]["warnings"]
    # 3 temiz + 2 ihlalli = 5 şişe: OKS bonusu yok; 20 şişe sayacına eklenir
    r = rp(game, {**red, "teleop_gdt": 15}, {})
    assert r["red"]["auto_bonus"] == 0 and r["red"]["bottle_bonus"] == 1
    # İhlal işaretlenmeden sayaç doldurulursa uyarı
    s = score(game, {"auto_touch_gdt": 1})["red"]
    assert any("Kumandaya dokundu" in w for w in s["extras"]["warnings"])
    assert game.sanitize({"auto_touch_gdt": 99})["auto_touch_gdt"] == 40


def test_pota_over_allowance_is_not_scored(game):
    """Kılavuz 2.4.1.2: hatalı sokulan topla kazanılan pota puanı sayılmaz."""
    # 4 şişe → top hakkı 0: potadaki top puan getirmez, uyarı çıkar
    s = score(game, {"teleop_gdt": 4, "pota_balls": 1})["red"]
    assert any("top hakkı" in w for w in s["extras"]["warnings"])
    assert s["breakdown"]["teleop"]["pota"] == 0 and s["total_score"] == 8
    assert (s["extras"]["pota_balls_counted"], s["extras"]["pota_balls_excess"]) == (0, 1)
    # 12 şişe → 2 top hakkı; potada 5 top: yalnız 2'si sayılır
    s = score(game, {"auto_gdt": 2, "teleop_gdt": 10, "pota_balls": 5})["red"]
    assert s["breakdown"]["teleop"]["pota"] == 20 and s["extras"]["pota_points"] == 20
    assert (s["extras"]["pota_balls_counted"], s["extras"]["pota_balls_excess"]) == (2, 3)
    assert s["total_score"] == 8 + 20 + 20
    # Hak sınırında kesinti ve uyarı yok
    s = score(game, {"teleop_gdt": 10, "pota_balls": 2})["red"]
    assert s["breakdown"]["teleop"]["pota"] == 20 and s["extras"]["pota_balls_excess"] == 0
    assert not any("top hakkı" in w for w in s["extras"]["warnings"])


def test_sanitize_limits(game):
    d = game.sanitize({"pota_balls": 12, "auto_gdt": -3, "pen_auto_midline": 5,
                       "auto_leave_r1": "true", "team_statuses": {"red": {"r1": "ready"}}})
    assert d["pota_balls"] == 8
    assert d["auto_gdt"] == 0
    assert d["pen_auto_midline"] == 2
    assert d["auto_leave_r1"] is True
    assert d["team_statuses"] == {"red": {"r1": "ready"}}


# ---------------------------------------------------------------------- SP
def rp(game, red, blue, red_score=None, blue_score=None, statuses=None, match_type="qualification"):
    sd = {"red": red, "blue": blue}
    if statuses:
        sd["team_statuses"] = statuses
    calc = game.calculate_match(sd)
    return game.calculate_ranking_points(
        match_type,
        calc["red"]["total_score"] if red_score is None else red_score,
        calc["blue"]["total_score"] if blue_score is None else blue_score,
        sd, ["1001", "1002"], ["2001", "2002"],
    )


def test_sp_win_tie(game):
    r = rp(game, {"teleop_gdt": 1}, {})
    assert r["red"]["result"] == 2 and r["blue"]["result"] == 0
    r = rp(game, {}, {})
    assert r["red"]["result"] == 1 and r["blue"]["result"] == 1


def test_sp_bonuses_also_for_loser(game):
    # Mavi kaybeder ama OKS'de 5 şişe ve toplam 20 şişe getirir
    r = rp(game, {"pota_balls": 8, "teleop_gdt": 40}, {"auto_gdt": 5, "teleop_gdt": 15})
    assert r["blue"] == {"result": 0, "auto_bonus": 1, "bottle_bonus": 1, "total": 2}
    assert r["teams"]["2001"]["total"] == 2


def test_sp_max_five(game):
    r = rp(game, {"auto_gdt": 10, "teleop_gdt": 30}, {})
    # 2 + 1 + 2 = 5 (tavan)
    assert r["red"]["total"] == 5
    assert r["red"]["bottle_bonus"] == 2


def test_sp_red_card_and_no_show_zero_only_that_team(game):
    r = rp(game, {"teleop_gdt": 5, "red_card_r1": True}, {},
           statuses={"blue": {"r1": "ry", "r2": "ready"}})
    assert r["teams"]["1001"]["total"] == 0 and r["teams"]["1001"]["zero_reason"] == "Kırmızı kart"
    assert r["teams"]["1002"]["total"] == 2
    assert r["teams"]["2001"]["total"] == 0 and r["teams"]["2001"]["zero_reason"] == "Robot yok"
    assert r["teams"]["2002"]["total"] == 0  # kaybetti, bonus yok


def test_practice_gives_no_sp(game):
    r = rp(game, {"auto_gdt": 10, "teleop_gdt": 30}, {}, match_type="practice")
    assert all(t["total"] == 0 for t in r["teams"].values())


# ---------------------------------------------------------------- sıralama
def match(n, red_teams, blue_teams, red, blue, statuses=None, surrogates=None, game=None):
    sd = {"red": red, "blue": blue}
    if statuses:
        sd["team_statuses"] = statuses
    calc = game.calculate_match(sd)
    return {
        "match_number": n, "match_type": "qualification", "status": "completed",
        "red_alliance": red_teams, "blue_alliance": blue_teams,
        "surrogate_teams": surrogates or [],
        "red_score": calc["red"]["total_score"], "blue_score": calc["blue"]["total_score"],
        "scoring_data": sd,
    }


def test_ranking_tiebreak_order(game):
    # A ve B aynı SP; A'nın cezasız ortalaması daha yüksek (B ceza puanıyla kazanmış)
    m1 = match(1, ["A", "X"], ["Y", "Z"], {"teleop_gdt": 10}, {}, game=game)          # A: 20 puan, kazandı
    m2 = match(2, ["B", "W"], ["V", "U"], {"teleop_gdt": 1}, {"pen_field_exit": 3}, game=game)  # B: 2+15, kazandı
    ranking = game.rank_teams([m1, m2])
    order = [r["team"] for r in ranking]
    assert order.index("A") < order.index("B")
    a = next(r for r in ranking if r["team"] == "A")
    b = next(r for r in ranking if r["team"] == "B")
    assert a["total_sp"] == b["total_sp"] == 2
    assert a["average_no_penalty"] == 20 and b["average_no_penalty"] == 2
    assert [d["id"] for d in a["tie_breaker"]] == [
        "total_sp", "average_no_penalty", "average_auto", "average_pota", "lottery"]


def test_ranking_auto_then_pota(game):
    m1 = match(1, ["A", "X"], ["Y", "Z"], {"auto_gdt": 1}, {}, game=game)        # 4 puan, OKS 4
    m2 = match(2, ["B", "W"], ["V", "U"], {"teleop_gdt": 2}, {}, game=game)      # 4 puan, OKS 0
    ranking = game.rank_teams([m1, m2])
    order = [r["team"] for r in ranking]
    assert order.index("A") < order.index("B")


def test_ranking_full_tie_needs_lottery(game):
    m1 = match(1, ["A", "X"], ["Y", "Z"], {"teleop_gdt": 1}, {}, game=game)
    m2 = match(2, ["B", "W"], ["V", "U"], {"teleop_gdt": 1}, {}, game=game)
    ranking = game.rank_teams([m1, m2])
    a = next(r for r in ranking if r["team"] == "A")
    assert a.get("needs_lottery") is True
    ranking = game.rank_teams([m1, m2], lottery={"B": 9, "A": 1, "X": 5, "W": 4})
    order = [r["team"] for r in ranking]
    assert order.index("B") < order.index("A")


def test_ranking_red_card_counts_match_with_zero_sp(game):
    m1 = match(1, ["A", "X"], ["Y", "Z"], {"teleop_gdt": 5, "red_card_r1": True}, {}, game=game)
    ranking = {r["team"]: r for r in game.rank_teams([m1])}
    assert ranking["A"]["total_sp"] == 0 and ranking["A"]["matches_played"] == 1
    assert ranking["A"]["red_cards"] == 1
    assert ranking["X"]["total_sp"] == 2


def test_ranking_surrogate_vs_no_show(game):
    # S fikstürde yedek: sayılmaz. N "Robot yok": oynamış sayılır, 0 SP.
    m1 = match(1, ["S", "N"], ["Y", "Z"], {"teleop_gdt": 5}, {},
               statuses={"red": {"r1": "ready", "r2": "ry"}}, surrogates=["S"], game=game)
    ranking = {r["team"]: r for r in game.rank_teams([m1])}
    assert "S" not in ranking
    assert ranking["N"]["matches_played"] == 1 and ranking["N"]["total_sp"] == 0


# ---------------------------------------------------------------- play-off
def test_playoff_tiebreak(game):
    # Eşit skor: daha az ceza puanı veren kazanır
    sd = {"red": {"teleop_gdt": 5, "pen_field_exit": 1}, "blue": {"teleop_gdt": 5, "pen_human": 1}}
    calc = game.calculate_match(sd)
    assert calc["red"]["total_score"] == calc["blue"]["total_score"] == 15
    # Kırmızı 20 puan; mavi 10 + kırmızının cezasından 10 = 20. Kırmızı daha çok ceza verdi.
    sd2 = {"red": {"teleop_gdt": 10, "pen_opp_atm": 1}, "blue": {"teleop_gdt": 5}}
    c2 = game.calculate_match(sd2)
    assert c2["red"]["total_score"] == c2["blue"]["total_score"] == 20
    assert game.playoff_winner(20, 20, sd2) == "blue"
    # Ceza eşit → OKS puanı yüksek olan
    sd3 = {"red": {"auto_gdt": 1}, "blue": {"teleop_gdt": 2}}
    assert game.playoff_winner(4, 4, sd3) == "red"
    # OKS eşit → pota puanı yüksek olan
    sd4 = {"red": {"teleop_gdt": 5, "pota_balls": 1}, "blue": {"teleop_gdt": 10}}
    c4 = game.calculate_match(sd4)
    assert c4["red"]["total_score"] == c4["blue"]["total_score"] == 20
    assert game.playoff_winner(20, 20, sd4) == "red"
    # Hepsi eşit → tekrar
    assert game.playoff_winner(15, 15, sd) is None


def test_schema_keys_match_calculator(game):
    """Şemadaki her alan hesaplayıcının okuduğu bir anahtara karşılık gelmeli."""
    keys = set()
    for section in game.scoring_schema()["sections"]:
        for group in section["groups"]:
            for f in group["fields"]:
                if f["type"] == "per_robot":
                    keys.update({f"{f['key']}_r1", f"{f['key']}_r2"})
                elif f["type"] != "computed":
                    keys.add(f["key"])
    normalized = set(game._norm({}).keys())
    assert keys == normalized
