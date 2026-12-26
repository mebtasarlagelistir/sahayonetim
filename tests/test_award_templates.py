"""
Ödül şablonları, otomatik ödül önerileri ve ödül kuralları (Flask test client, geçici veritabanı).

Kapsam:
- Şablonlar oyun paketinden gelir: İstanbul ve Su'da eski 13 ödül (adlar değişmedi),
  Geri Dönüştür'de Oyun Kılavuzu'ndaki adlarla 8 jüri + Otonom Mod + 4 ittifak ödülü.
- İttifak ödüllerinin adları play-off sonunda kendiliğinden yazılan adlarla aynıdır
  (Geri Dönüştür: "Kazanan/Finalist İttifak Ödülü").
- Otonom Mod Ödülü: eleme maçlarındaki ortalama OKS puanına göre aday listesi;
  eşitlik işaretlenir, liste eşit takımı dışarıda bırakmaz. Eski oyunda öneri yok.
- "Bir takım en fazla bir jüri ödülü (Jüri Özel Ödülü hariç)": kayıt engellenmez, uyarı
  döner; robot performansı ödülleri bundan bağımsızdır. Eski oyunda bu kural yok.
- Atanmış ödülün takımı boşaltılınca ödül tören listesinden çıkar.

Çalıştırma: python -m pytest tests/test_award_templates.py -q
"""

from src.core.games import get_game
from src.core.games.awards import (
    PLAYOFF_CHAMPION_AWARDS,
    PLAYOFF_FINALIST_AWARDS,
    jury_award_conflicts,
)
from tests.test_game_event_flow import (
    GD, IS, _build_app_on_temp_db, _client, _label_of, _new_event, _play, _qual, _teams,
)

LEGACY_NAMES = [
    "İlham Verici Takım Şampiyonu",
    "İletişim Ödülü Şampiyonu",
    "Kalite Ödülü Şampiyonu",
    "Kontrol Ödülü Şampiyonu",
    "Tasarım Ödülü Şampiyonu",
    "Takım Ruhu Ödülü Şampiyonu",
    "Usta–Çırak Ödülü Şampiyonu",
    "Jüri Özel Ödülü (Parlayan Takım Ödülü) Şampiyonu",
    "Otonom Mod Ödülü Şampiyonu",
    "Robot Performansı Kazanan İttifak (1)",
    "Robot Performansı Kazanan İttifak (2)",
    "Robot Performansı Finalist İttifak (1)",
    "Robot Performansı Finalist İttifak (2)",
]
JURY_SPECIAL = "Jüri Özel Ödülü (Parlak Takım Ödülü)"
GD_JURY = [
    "İlham Verici Takım Ödülü", "Yaratıcı Tasarım Ödülü", "Kontrol Ödülü", "Kalite Ödülü",
    "İletişim Ödülü", "Takım Ruhu Ödülü", "Usta-Çırak Ödülü", JURY_SPECIAL,
]
GD_CHAMPION = ["Kazanan İttifak Ödülü (1)", "Kazanan İttifak Ödülü (2)"]
GD_FINALIST = ["Finalist İttifak Ödülü (1)", "Finalist İttifak Ödülü (2)"]


def _winner(award, team):
    return {"award_name": award, "winner_team_number": team, "winner_team_name": f"T{team}"}


# ------------------------------------------------------------------ şablonlar
def test_legacy_templates_are_unchanged():
    templates = get_game(IS).award_templates()
    assert [t["name"] for t in templates] == LEGACY_NAMES
    assert [t["type"] for t in templates] == ["Jüri"] * 8 + ["Performans"] * 5
    assert all(t["description"] and t["icon"] for t in templates)
    # Açıklama törende seyirci ekranında okunur: görevliye yönelik not içermez
    assert not any("Ödül Atama" in t["description"] for t in templates)
    assert get_game(IS).award_rules["one_jury_award_per_team"] is False


def test_geri_donustur_templates():
    templates = get_game(GD).award_templates()
    names = [t["name"] for t in templates]
    # Kılavuzdaki "Robot Performansına Dayalı Ödüller" sırası: Kazanan, Finalist, Otonom Mod
    assert names == GD_JURY + GD_CHAMPION + GD_FINALIST + ["Otonom Mod Ödülü"]
    assert get_game(GD).playoff_award_names() == {"champion": GD_CHAMPION, "finalist": GD_FINALIST}
    assert get_game(IS).playoff_award_names() == {
        "champion": PLAYOFF_CHAMPION_AWARDS, "finalist": PLAYOFF_FINALIST_AWARDS,
    }
    assert len(set(names)) == len(names) == 13
    by_name = {t["name"]: t for t in templates}
    assert all(by_name[n]["type"] == "Jüri" and "auto" not in by_name[n] for n in GD_JURY)
    assert by_name["Otonom Mod Ödülü"]["auto"] == "auto_average"
    assert [by_name[n]["auto"] for n in GD_CHAMPION] == ["playoff_champion"] * 2
    assert [by_name[n]["auto"] for n in GD_FINALIST] == ["playoff_finalist"] * 2
    # Açıklamalar kılavuzun "Kısaca" satırlarıdır
    assert by_name["Takım Ruhu Ödülü"]["description"] == (
        "Herkesin söz hakkı olduğu, birbirine destek olan ve birlikte eğlenerek çalışan takımın ödülü."
    )
    assert "M10, oynanırsa M11" in by_name[GD_CHAMPION[0]]["description"]
    rules = get_game(GD).award_rules
    assert rules["one_jury_award_per_team"] is True
    assert rules["jury_limit_exempt_prefixes"] == ["Jüri Özel Ödülü"]


def test_templates_api_follows_event_game():
    app, _ds = _build_app_on_temp_db()
    client = _client(app)
    _new_event(client, "GD Ödül", GD)
    data = client.get("/api/awards/templates").get_json()
    assert data["game"]["id"] == GD and data["title"] == "Geri Dönüştür ödül şablonu"
    assert len(data["templates"]) == 13 and data["rules"]["one_jury_award_per_team"] is True

    _new_event(client, "IS Ödül", IS)
    data = client.get("/api/awards/templates").get_json()
    assert data["game"]["id"] == IS
    assert [t["name"] for t in data["templates"]] == LEGACY_NAMES
    assert data["rules"]["one_jury_award_per_team"] is False

    # Şablon, Ödül Yönetimi'nin kaydettiği biçimle uyumludur
    assert client.post("/api/awards", json=data["templates"]).get_json()["count"] == 13
    saved = client.get("/api/awards").get_json()
    assert [a["name"] for a in saved] == LEGACY_NAMES and saved[0]["type"] == "Jüri"


# ------------------------------------------------------------------ otomatik öneri
def test_autonomous_award_candidates_from_average_oks():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Otonom", GD)
    _teams(ds, 8)

    empty = client.get("/api/awards/suggestions").get_json()
    assert empty["suggestions"] == {} and empty["completed_count"] == 0

    # OKS puanı: şişe başına 4. Maç 1: 100,101 → 20 | 102,103 → 8
    #                           Maç 2: 100,102 → 4  | 104,105 → 12
    #                           Maç 3: 106,107 → 12 | 101,103 → 0
    m1 = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    m2 = _qual(ds, ev["id"], 2, ["100", "102"], ["104", "105"])
    m3 = _qual(ds, ev["id"], 3, ["106", "107"], ["101", "103"])
    _play(client, m1, {"auto_gdt": 5}, {"auto_gdt": 2})
    _play(client, m2, {"auto_gdt": 1}, {"auto_gdt": 3})
    _play(client, m3, {"auto_gdt": 3}, {})

    data = client.get("/api/awards/suggestions").get_json()
    assert data["game"] == GD and data["completed_count"] == 3
    suggestion = data["suggestions"]["Otonom Mod Ödülü"]
    assert suggestion["basis"] == "Sıralama maçlarında ortalama OKS puanı"
    got = [(c["team"], c["value"], c["place"], c["tied"]) for c in suggestion["candidates"]]
    # Ortalamalar: 100 → 12, 104/105/106/107 → 12, 101 → 10, 102 → 6, 103 → 4
    assert {g[0] for g in got} == {"100", "104", "105", "106", "107"} and len(got) == 5
    assert all(value == 12 and place == 1 and tied for _t, value, place, tied in got)
    by_team = {c["team"]: c for c in suggestion["candidates"]}
    assert by_team["100"]["matches_played"] == 2 and by_team["100"]["name"] == "T0"

    # Öneri atama yapmaz
    assert client.get("/api/award-winners").get_json() == []


def test_autonomous_candidates_keep_ties_at_the_cut():
    game = get_game(GD)
    ranked = [
        {"team": str(100 + i), "average_auto": value, "total_sp": 0, "matches_played": 3, "rank": i + 1}
        for i, value in enumerate([20, 16, 12, 8, 4, 4, 4, 0])
    ]
    ranked.append({"team": "999", "average_auto": 50, "total_sp": 0, "matches_played": 0, "rank": 9})
    candidates = game.award_suggestions(ranked)["Otonom Mod Ödülü"]["candidates"]
    assert [c["team"] for c in candidates] == ["100", "101", "102", "103", "104", "105", "106"]
    assert [c["place"] for c in candidates] == [1, 2, 3, 4, 5, 5, 5]
    assert [c["tied"] for c in candidates] == [False, False, False, False, True, True, True]
    assert game.award_suggestions([]) == {}


def test_autonomous_average_skips_matches_robot_did_not_play():
    from src.core.games import get_game
    game = get_game(GD)

    def m(n, red, oks, statuses=None):
        sd = {"red": {"auto_gdt": oks}, "blue": {}}
        if statuses:
            sd["team_statuses"] = {"red": statuses}
        return {"id": n, "status": "completed", "match_type": "qualification",
                "red_alliance": red, "blue_alliance": ["8", "9"], "scoring_data": sd}

    ranked = game.rank_teams([
        m(1, ["1", "2"], 10, {"r1": "ready", "r2": "ry"}),
        m(2, ["1", "3"], 10, {"r1": "ready", "r2": "bypass"}),
        m(3, ["2", "4"], 1),
    ])
    rows = {r["team"]: r for r in ranked}
    # Sıralama eşitliğindeki ortalama kılavuzdaki gibi bütün maçları sayar
    assert rows["2"]["average_auto"] == 22 and rows["2"]["average_robot_auto"] == 4
    candidates = {c["team"]: c for c in game.award_suggestions(ranked)["Otonom Mod Ödülü"]["candidates"]}
    assert candidates["1"]["value"] == 40 and candidates["1"]["place"] == 1
    assert candidates["2"]["value"] == 4 and candidates["2"]["matches_played"] == 1
    assert "3" not in candidates  # robotu hiç oynamadı


def test_legacy_game_has_no_suggestions():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "IS Öneri", IS)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    _play(client, mid, {}, {}, complete_body={"red_score": 10, "blue_score": 5})
    data = client.get("/api/awards/suggestions").get_json()
    assert data["game"] == IS and data["suggestions"] == {} and "error" not in data
    assert data["rules"]["one_jury_award_per_team"] is False


# ------------------------------------------------------------------ jüri ödülü kuralı
def test_jury_award_conflicts_helper():
    awards = get_game(GD).award_templates()
    winners = [
        _winner("Kalite Ödülü", "100"), _winner("Kontrol Ödülü", "100"),
        _winner("Otonom Mod Ödülü", "100"), _winner(GD_CHAMPION[0], "100"),
        _winner("İletişim Ödülü", "101"), _winner("Takım Ruhu Ödülü", ""),
        _winner(JURY_SPECIAL, "100"), _winner(JURY_SPECIAL, "101"),
    ]
    exempt = get_game(GD).award_rules["jury_limit_exempt_prefixes"]
    assert jury_award_conflicts(awards, winners, exempt) == [
        {"team": "100", "awards": ["Kalite Ödülü", "Kontrol Ödülü"]},
    ]
    # Hariç tutma verilmezse Jüri Özel Ödülü de sayılır
    assert [c["team"] for c in jury_award_conflicts(awards, winners)] == ["100", "101"]
    assert jury_award_conflicts(awards, winners[2:], exempt) == []
    assert jury_award_conflicts([], winners) == []


def test_one_jury_award_per_team_warns_but_saves():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    _new_event(client, "GD Kural", GD)
    _teams(ds, 4)
    templates = client.get("/api/awards/templates").get_json()["templates"]
    assert client.post("/api/awards", json=templates).status_code == 200

    # Jüri ödülü + ittifak ödülü + Otonom Mod + Jüri Özel Ödülü: kural ihlali değil
    r = client.post("/api/award-winners", json=[
        _winner("Kalite Ödülü", "100"), _winner(GD_CHAMPION[0], "100"),
        _winner("Otonom Mod Ödülü", "100"), _winner(JURY_SPECIAL, "100"),
    ]).get_json()
    assert r["ok"] is True and r["warnings"] == []

    # İkinci jüri ödülü: kaydedilir, uyarı döner
    r = client.post("/api/award-winners", json=[_winner("Kontrol Ödülü", "100")]).get_json()
    assert r["ok"] is True and len(r["warnings"]) == 1
    warning = r["warnings"][0]
    assert warning["rule"] == "one_jury_award_per_team" and warning["team"] == "100"
    assert warning["awards"] == ["Kalite Ödülü", "Kontrol Ödülü"]
    winners = {w["award_name"]: w["winner_team_number"] for w in client.get("/api/award-winners").get_json()}
    assert winners["Kontrol Ödülü"] == "100" and len(winners) == 5

    # Sunucu kuralı ve hariç tutulan ödülü Ödül Atama sayfasına bildirir
    rules = client.get("/api/awards/suggestions").get_json()["rules"]
    assert rules == {"one_jury_award_per_team": True, "jury_limit_exempt_prefixes": ["Jüri Özel Ödülü"]}

    # Takımı boşaltılan ödül tören listesinden çıkar, uyarı kalkar
    r = client.post("/api/award-winners", json=[_winner("Kontrol Ödülü", "")]).get_json()
    assert r["warnings"] == []
    names = [w["award_name"] for w in client.get("/api/award-winners").get_json()]
    assert "Kontrol Ödülü" not in names and len(names) == 4


def test_legacy_game_has_no_jury_rule():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    _new_event(client, "IS Kural", IS)
    _teams(ds, 4)
    templates = client.get("/api/awards/templates").get_json()["templates"]
    client.post("/api/awards", json=templates)
    r = client.post("/api/award-winners", json=[
        _winner("Kalite Ödülü Şampiyonu", "100"), _winner("Kontrol Ödülü Şampiyonu", "100"),
    ]).get_json()
    assert r["ok"] is True and r["warnings"] == []


# ------------------------------------------------------------------ play-off ödülleri
def test_playoff_writes_alliance_awards_with_game_names():
    """Play-off bitince ittifak ödülleri Geri Dönüştür şablonundaki adlarla yazılır."""
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Final", GD)
    _teams(ds, 12)
    alliances = [[str(100 + 2 * i), str(100 + 2 * i + 1)] for i in range(6)]
    r = client.post("/api/match-schedule/generate-finals", json={
        "start_date": "2027-01-21", "start_time": "14:00",
        "format": "double_elimination_6", "alliances": alliances, "clear_existing": True,
    })
    assert r.status_code == 200, r.get_data(as_text=True)

    def final(label):
        finals = ds.get_match_schedule(event_id=ev["id"], match_type="final")
        return next(x for x in finals if _label_of(x) == label)

    # Her maçı kırmızı kazanır; M10'da üst kademe şampiyonu (kırmızı) kazanınca turnuva biter
    for label in ["M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8", "M9", "M10"]:
        match = final(label)
        assert match["red_alliance"] and match["blue_alliance"], label
        _play(client, match["id"], {"teleop_gdt": 10}, {"teleop_gdt": 5})

    m10 = final("M10")
    rows = client.get("/api/award-winners").get_json()
    # Tören sırası ödül listesindeki yerden gelir (eskiden 0 alıp törenin başına geçiyordu)
    order = {w["award_name"]: w["presentation_order"] for w in rows}
    sequence = [order[n] for n in GD_CHAMPION + GD_FINALIST]
    assert sequence == sorted(sequence) and min(sequence) > 0, order
    winners = {w["award_name"]: w["winner_team_number"] for w in rows}
    assert winners == {
        GD_CHAMPION[0]: m10["red_alliance"][0], GD_CHAMPION[1]: m10["red_alliance"][1],
        GD_FINALIST[0]: m10["blue_alliance"][0], GD_FINALIST[1]: m10["blue_alliance"][1],
    }
