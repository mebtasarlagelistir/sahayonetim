"""
Oyun seçimi ve Geri Dönüştür maç akışı (Flask test client, geçici veritabanı).

Kapsam:
- Etkinlik oyunla açılır; oyun alanı olmayan etkinlik İstanbul ve Su sayılır.
- /api/game/schema, /api/events, /api/public/event-info ve /js/scoring_constants.js
  aktif etkinliğin oyununu döndürür.
- Geri Dönüştür maçı: tabletten skor → tamamlama → toplamlar ve SP sunucuda hesaplanır.
- Skor düzeltilince SP yeniden hesaplanır (bayat SP kalmaz).
- Play-off beraberliği oyunun kuralıyla bozulur; bozulamazsa braket ilerlemez.
- Aynı sunucuda iki oyunun etkinliği arasında geçiş.

Çalıştırma: python -m pytest tests/test_game_event_flow.py -q
"""

import re
import tempfile
from pathlib import Path

GD = "geri_donustur_2026"
IS = "istanbul_su_2025"


def _build_app_on_temp_db():
    import app_web
    from src.core.storage import DataStore

    tmp = Path(tempfile.mkdtemp(prefix="memskor_game_"))
    real = app_web.DataStore
    app_web.DataStore = lambda base_path=None: real(base_path=tmp)
    try:
        app, _socketio = app_web.create_app()
    finally:
        app_web.DataStore = real
    app.config["TESTING"] = True
    return app, DataStore(base_path=tmp)


def _client(app):
    client = app.test_client()
    with client.session_transaction() as s:
        s["user"] = "admin"
    return client


def _new_event(client, name, game=None):
    body = {"name": name}
    if game:
        body["game"] = game
    r = client.post("/api/events", json=body)
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _teams(ds, n=12):
    ds.save_teams([
        {"number": str(100 + i), "name": f"T{i}", "school": "X", "city": "Y"} for i in range(n)
    ])


def _qual(ds, event_id, number, red, blue):
    return ds.create_match(
        match_number=number, match_type="qualification", field_number=1,
        match_date="2027-01-20", match_time=f"10:{number:02d}",
        red_alliance=red, blue_alliance=blue, event_id=event_id,
    )


READY = {"red": {"r1": "ready", "r2": "ready"}, "blue": {"r1": "ready", "r2": "ready"}}


def _play(client, match_id, red, blue, statuses=None, complete_body=None, approve=True, expect_status=None):
    statuses = statuses or READY
    r = client.post("/api/match-control/start", json={
        "match_id": match_id, "match_source": "schedule", "team_statuses": statuses,
    })
    assert r.status_code == 200, r.get_data(as_text=True)
    for alliance, data in (("red", red), ("blue", blue)):
        r = client.post("/api/match-control/score/detailed", json={
            "match_id": match_id, "alliance": alliance, "scoring_data": data, "match_source": "schedule",
        })
        assert r.status_code == 200, r.get_data(as_text=True)
    if approve:
        # Hakemler girişi bitirir, Baş Hakem onaylar (onaysız resmi maç tamamlanmaz)
        for alliance in ("red", "blue"):
            r = client.post("/api/referee/submit", json={
                "match_id": match_id, "alliance": alliance, "match_source": "schedule",
            })
            assert r.status_code == 200, r.get_data(as_text=True)
        r = client.post("/api/referee/approve", json={"match_id": match_id, "match_source": "schedule"})
        assert r.status_code == 200, r.get_data(as_text=True)
    body = {"match_id": match_id, "match_source": "schedule", "team_statuses": statuses}
    body.update(complete_body or {})
    r = client.post("/api/match-control/complete", json=body)
    if expect_status is not None:
        assert r.status_code == expect_status, r.get_data(as_text=True)
        return r.get_json()
    assert r.status_code == 200, r.get_data(as_text=True)
    return r.get_json()


def _match(ds, event_id, match_id):
    return next(m for m in ds.get_match_schedule(event_id=event_id) if m["id"] == match_id)


# ------------------------------------------------------------------ oyun seçimi
def test_event_game_binding_and_schema():
    app, ds = _build_app_on_temp_db()
    client = _client(app)

    # Doğrudan (eski yol) açılan etkinlikte oyun alanı yok → İstanbul ve Su
    legacy_id = ds.create_event("Eski Turnuva")
    ds.set_active_event(legacy_id)
    assert ds.get_event_game_id(legacy_id) == IS
    assert client.get("/api/game/schema").get_json()["id"] == IS
    js = client.get("/js/scoring_constants.js").get_data(as_text=True)
    assert "AUTO_BENT1_POINTS" in js and IS in js

    # Oyunla açılan etkinlik aktif olur
    created = _new_event(client, "3. TG", GD)
    assert created["game"] == GD and created["season"] == "2026-2027"
    schema = client.get("/api/game/schema").get_json()
    assert schema["id"] == GD
    assert schema["timings"]["transition"] == 10 and schema["timings"]["endgame_warning"] == 0
    assert [s["id"] for s in schema["scoring_schema"]["sections"]] == ["auto", "teleop", "penalties"]
    info = client.get("/api/public/event-info").get_json()
    assert info["game"] == GD and info["game_name"] == "Geri Dönüştür"
    js = client.get("/js/scoring_constants.js").get_data(as_text=True)
    assert GD in js and "AUTO_BENT1_POINTS" not in js

    events = {e["id"]: e for e in client.get("/api/events").get_json()}
    assert events[legacy_id]["game"] == IS and events[created["id"]]["game"] == GD

    # Eski etkinliğe geri dönülünce eski oyun gelir
    assert client.post("/api/events/active", json={"id": legacy_id}).status_code == 200
    assert client.get("/api/game/schema").get_json()["id"] == IS
    assert client.get(f"/api/game/schema?event_id={created['id']}").get_json()["id"] == GD

    games = client.get("/api/games").get_json()
    assert [g["id"] for g in games] == [GD, IS] and games[0]["current"] is True

    assert client.post("/api/events", json={"name": "X", "game": "yok"}).status_code == 400


def test_game_locked_after_scores():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "Kilit", GD)
    _teams(ds, 4)
    # Maç oynanmadan oyun değiştirilebilir
    r = client.post("/api/event", json={"game": IS})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert ds.get_event_game_id(ev["id"]) == IS
    assert ds.get_event()["season"] == "2025-2026"
    r = client.post("/api/event", json={"game": GD})
    assert r.status_code == 200 and ds.get_event_game_id(ev["id"]) == GD

    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    _play(client, mid, {"teleop_gdt": 5}, {})
    r = client.post("/api/event", json={"game": IS})
    assert r.status_code == 400
    assert ds.get_event_game_id(ev["id"]) == GD
    # Oyun dışındaki alanlar kaydedilmeye devam eder ve oyunu silmez
    r = client.post("/api/event", json={"location": {"city": "İstanbul"}})
    assert r.status_code == 200 and ds.get_event_game_id(ev["id"]) == GD


# ---------------------------------------------------------------- maç akışı
def test_geri_donustur_match_scores_and_sp_are_server_side():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Maç", GD)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])

    red = {"auto_leave_r1": True, "auto_park_r1": True, "auto_gdt": 5, "teleop_gdt": 15,
           "pota_balls": 4, "teleop_park_r1": True, "atm_bottles": 2}
    blue = {"teleop_gdt": 3, "pen_field_exit": 1, "red_card_r2": True}
    # İstemci yanlış toplam gönderse de sunucu kendi hesabını kaydeder
    _play(client, mid, red, blue, complete_body={"red_score": 1, "blue_score": 999})

    m = _match(ds, ev["id"], mid)
    # Kırmızı: 4+4+20 (OKS) + 30+2+40+4 (SKS) + 5 (mavinin cezası) = 109; mavi: 6
    assert (m["red_score"], m["blue_score"]) == (109, 6)
    assert m["status"] == "completed"
    assert not m.get("surrogate_teams")
    rp = m["scoring_data"]["ranking_points"]
    assert rp["game"] == GD
    assert rp["teams"]["100"] == {"result": 2, "auto_bonus": 1, "bottle_bonus": 1, "total": 4}
    assert rp["teams"]["101"]["total"] == 4
    assert rp["teams"]["102"]["total"] == 0
    assert rp["teams"]["103"]["zero_reason"] == "Kırmızı kart"
    assert m["scoring_data"]["team_statuses"] == READY

    data = client.get("/api/match-schedule/rankings").get_json()
    assert data["game"] == GD and data["uses_lottery"] is True
    assert [c["id"] for c in data["sp_columns"]] == ["result", "auto_bonus", "bottle_bonus"]
    ranks = {r["team"]: r for r in data["rankings"]}
    assert ranks["100"]["total_sp"] == 4 and ranks["100"]["rank"] in (1, 2)
    assert ranks["103"]["red_cards"] == 1 and ranks["103"]["matches_played"] == 1
    pub = client.get("/api/public/rankings").get_json()
    assert pub["game"] == GD and len(pub["rankings"]) == 4


def test_no_show_is_not_surrogate_in_geri_donustur():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD RY", GD)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    statuses = {"red": {"r1": "ready", "r2": "ry"}, "blue": {"r1": "ready", "r2": "ready"}}
    _play(client, mid, {"teleop_gdt": 5}, {}, statuses=statuses)
    m = _match(ds, ev["id"], mid)
    assert not m.get("surrogate_teams")
    ranks = {r["team"]: r for r in client.get("/api/match-schedule/rankings").get_json()["rankings"]}
    assert ranks["100"]["total_sp"] == 2
    assert ranks["101"]["total_sp"] == 0 and ranks["101"]["matches_played"] == 1


def test_score_edit_recalculates_sp():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Düzeltme", GD)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    _play(client, mid, {"teleop_gdt": 5}, {"teleop_gdt": 4})
    m = _match(ds, ev["id"], mid)
    assert (m["red_score"], m["blue_score"]) == (10, 8)
    assert m["scoring_data"]["ranking_points"]["teams"]["100"]["result"] == 2

    # Mavi 6 şişe olarak düzeltilir → mavi kazanır; SP de dönmeli
    r = client.post("/api/match-control/score", json={
        "match_id": mid, "match_source": "schedule", "red_score": 10, "blue_score": 8,
        "scoring_data": {"red": {"teleop_gdt": 5}, "blue": {"teleop_gdt": 6}},
    })
    assert r.status_code == 200, r.get_data(as_text=True)
    m = _match(ds, ev["id"], mid)
    assert (m["red_score"], m["blue_score"]) == (10, 12)
    teams = m["scoring_data"]["ranking_points"]["teams"]
    assert teams["100"]["result"] == 0 and teams["102"]["result"] == 2
    assert m["scoring_data"]["team_statuses"] == READY


def test_legacy_score_edit_recalculates_sp():
    """İstanbul ve Su: yalnızca toplam düzeltilse de SP nihai skorla tutarlı kalır."""
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "IS Düzeltme", IS)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    red = {"teleop_bent1_own": 5}   # 10 puan
    blue = {"teleop_bent1_own": 4}  # 8 puan
    _play(client, mid, red, blue, complete_body={
        "red_score": 10, "blue_score": 8, "scoring_data": {"red": red, "blue": blue}})
    m = _match(ds, ev["id"], mid)
    assert (m["red_score"], m["blue_score"]) == (10, 8)
    assert m["scoring_data"]["ranking_points"]["red"] == {"result": 2, "climb": 0, "auto": 0, "total": 2}
    assert set(m["scoring_data"].keys()) == {"red", "blue", "ranking_points"}

    r = client.post("/api/match-control/score", json={
        "match_id": mid, "match_source": "schedule", "blue_score": 12})
    assert r.status_code == 200, r.get_data(as_text=True)
    m = _match(ds, ev["id"], mid)
    assert (m["red_score"], m["blue_score"]) == (10, 12)
    assert m["scoring_data"]["ranking_points"]["red"]["result"] == 0
    assert m["scoring_data"]["ranking_points"]["blue"]["result"] == 2


def test_legacy_no_show_stays_surrogate():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "IS RY", IS)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    statuses = {"red": {"r1": "ready", "r2": "ry"}, "blue": {"r1": "ready", "r2": "ready"}}
    red = {"teleop_bent1_own": 5}
    _play(client, mid, red, {}, statuses=statuses, complete_body={
        "red_score": 10, "blue_score": 0, "scoring_data": {"red": red, "blue": {}}})
    m = _match(ds, ev["id"], mid)
    assert m["surrogate_teams"] == ["101"]
    ranks = {r["team"] for r in client.get("/api/match-schedule/rankings").get_json()["rankings"]}
    assert "101" not in ranks and "100" in ranks


# ------------------------------------------------------------------ play-off
def _label_of(match):
    m = re.search(r"label=(M\d+)", match.get("notes") or "")
    return m.group(1) if m else None


def test_playoff_tie_uses_game_rule_and_replay():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Playoff", GD)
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

    # M1 (İ4–İ5): skor 20–20; kırmızı ceza verdi → mavi kazanır ve M3'e gider
    m1 = final("M1")
    out = _play(client, m1["id"], {"teleop_gdt": 10, "pen_opp_atm": 1}, {"teleop_gdt": 5})
    m1 = final("M1")
    assert (m1["red_score"], m1["blue_score"]) == (20, 20)
    assert out["playoff_advance"]["status"] == "advanced"
    assert final("M3")["blue_alliance"] == m1["blue_alliance"]
    assert final("M6")["blue_alliance"] == m1["red_alliance"]

    # M2: tam eşitlik → ilerleme yok (maç tekrarlanmalı)
    m2 = final("M2")
    out = _play(client, m2["id"], {"teleop_gdt": 5}, {"teleop_gdt": 5})
    assert out["playoff_advance"]["status"] == "skipped"
    assert not final("M4")["blue_alliance"]
    bracket = client.get("/api/public/playoff-bracket").get_json()
    by_label = {m.get("label"): m for rnd in bracket["bracket_rounds"] for m in rnd["matches"]}
    assert by_label["M1"]["winner"] == "blue"
    assert by_label["M2"]["winner"] == "tie"
    # Eşit skoru oyunun kuralı çözdüyse işaretlenir; çözemediyse tekrar gerekir
    assert by_label["M1"]["decided_by_rule"] is True and by_label["M1"]["needs_replay"] is False
    assert by_label["M2"]["needs_replay"] is True and by_label["M2"]["decided_by_rule"] is False
    assert out["playoff_advance"]["needs_replay"] is True


def test_match_timings_follow_event_game():
    """Geçiş süresi oyundan gelir: Geri Dönüştür 10 sn, İstanbul ve Su 5 sn."""
    from src.core.games import get_game
    from src.core.match_state import get_match_state_manager

    assert get_game(GD).state_durations() == {
        "autonomous": 30, "prepare_teleop": 10, "driver_controlled": 120, "post_match": 10}
    assert get_game(IS).state_durations() == {
        "autonomous": 30, "prepare_teleop": 5, "driver_controlled": 120, "post_match": 10}
    assert get_game(GD).timings["endgame_warning"] == 0
    assert get_game(IS).timings["endgame_warning"] == 30

    app, ds = _build_app_on_temp_db()
    client = _client(app)
    gd = _new_event(client, "GD Süre", GD)
    old = _new_event(client, "IS Süre", IS)
    manager = get_match_state_manager(ds)
    assert manager.get_timings(gd["id"])["prepare_teleop"] == 10
    assert manager.get_timings(old["id"])["prepare_teleop"] == 5

    # Durum geçişi ucu da etkinliğin oyununa göre süre döndürür
    _teams(ds, 4)
    client.post("/api/events/active", json={"id": gd["id"]})
    mid = _qual(ds, gd["id"], 1, ["100", "101"], ["102", "103"])
    r = client.post("/api/match-control/state", json={"match_id": mid, "state": "prepare_teleop"})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert r.get_json()["time_remaining"] == 10

    js = client.get("/js/scoring_constants.js").get_data(as_text=True)
    assert '"transition": 10' in js and "applyGameTimings" in js


def test_ranking_lottery_is_drawn_once_and_kept():
    """Bütün ölçütlerde eşit takımlar kurayla ayrılır; kura kaydedilir, yeniden çekilmez."""
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Kura", GD)
    _teams(ds, 4)
    m1 = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    m2 = _qual(ds, ev["id"], 2, ["100", "102"], ["101", "103"])
    same = {"teleop_gdt": 5}
    _play(client, m1, same, same)

    data = client.get("/api/match-schedule/rankings").get_json()
    assert sorted(data["lottery_groups"][0]) == ["100", "101", "102", "103"]
    assert all(r["needs_lottery"] for r in data["rankings"])
    assert data["pending_qualification_matches"] == 1

    # Sıralama maçları bitmeden kura çekilmez
    r = client.post("/api/match-schedule/rankings/lottery", json={})
    assert r.status_code == 400 and "1 maç kaldı" in r.get_json()["error"]

    _play(client, m2, same, same)
    r = client.post("/api/match-schedule/rankings/lottery", json={})
    assert r.status_code == 200, r.get_data(as_text=True)
    drawn = r.get_json()["drawn"]
    assert sorted(drawn) == ["100", "101", "102", "103"] and len(set(drawn.values())) == 4

    ranked = client.get("/api/match-schedule/rankings").get_json()["rankings"]
    assert [r["team"] for r in ranked] == sorted(drawn, key=lambda t: -drawn[t])
    assert not any(r.get("needs_lottery") for r in ranked)

    # İkinci çekiliş hiçbir şeyi değiştirmez; etkinlik kaydedilince kura silinmez
    again = client.post("/api/match-schedule/rankings/lottery", json={}).get_json()
    assert again["drawn"] == {}
    event = client.get("/api/event").get_json()
    event["ranking_lottery"] = {"100": 1}
    assert client.post("/api/event", json=event).status_code == 200
    assert ds.get_event_data(ev["id"])["ranking_lottery"] == drawn
    assert [r["team"] for r in client.get("/api/match-schedule/rankings").get_json()["rankings"]] == [r["team"] for r in ranked]

    # Eski oyunda kura yok
    _new_event(client, "IS Kura", IS)
    assert client.post("/api/match-schedule/rankings/lottery", json={}).status_code == 400


def test_results_preview_survives_screen_heartbeat():
    """Seyirci ekranı heartbeat'i (5 sn) sonuç önizlemesinin içeriğini düşürmemeli."""
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    _new_event(client, "GD Ekran", GD)
    sid = "screen_test_hb"
    assert client.post("/api/screens/heartbeat", json={"screen_id": sid, "view": "match"}).status_code == 200
    payload = {"type": "results", "match": {"match_number": 1, "match_type": "final"},
               "results": {"red_score": 20, "blue_score": 20, "decided_by_rule": True, "winner_side": "blue"}}
    r = client.post("/api/screens/preview", json={"view": "match", "mode": "preview", "duration_seconds": 45, "payload": payload})
    assert r.status_code == 200, r.get_data(as_text=True)
    for _ in range(2):
        assert client.post("/api/screens/heartbeat", json={"screen_id": sid, "view": "match"}).status_code == 200
        view = client.get(f"/api/screens/view?screen_id={sid}").get_json()
        assert view["preview_payload"] and view["preview_payload"]["results"]["winner_side"] == "blue"
    # "Maçı Göster" (canlı mod) önizlemeyi kapatır
    client.post("/api/screens/preview", json={"view": "match", "mode": "live"})
    client.post("/api/screens/heartbeat", json={"screen_id": sid, "view": "match"})
    assert client.get(f"/api/screens/view?screen_id={sid}").get_json()["preview_payload"] is None


# ------------------------------------------------------------------ Baş Hakem onayı kapısı
def test_complete_requires_head_referee_approval():
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, "GD Onay", GD)
    _teams(ds, 4)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    red, blue = {"teleop_gdt": 5}, {"teleop_gdt": 1}

    # Onay yok, gerekçe yok → maç tamamlanmaz
    body = _play(client, mid, red, blue, approve=False, expect_status=409)
    assert body["approval_required"] is True
    assert _match(ds, ev["id"], mid)["status"] != "completed"

    check = client.get(f"/api/match-control/approval-check?match_id={mid}&match_source=schedule").get_json()
    assert check == {"required": True, "approved": False, "red_submitted": False, "blue_submitted": False}

    # Baş Hakem kararıyla, gerekçe yazılarak tamamlanır; gerekçe maç kaydında kalır
    r = client.post("/api/match-control/complete", json={
        "match_id": mid, "match_source": "schedule", "team_statuses": READY,
        "approval_override_reason": "Mavi tablet bozuldu",
    })
    assert r.status_code == 200, r.get_data(as_text=True)
    m = _match(ds, ev["id"], mid)
    assert (m["status"], m["red_score"], m["blue_score"]) == ("completed", 10, 2)
    override = m["scoring_data"]["referee_meta"]["head"]["approval_override"]
    assert override["reason"] == "Mavi tablet bozuldu" and override["user"] == "admin"

    # Onaylı maçta gerekçe istenmez
    mid2 = _qual(ds, ev["id"], 2, ["100", "102"], ["101", "103"])
    _play(client, mid2, red, blue)
    m2 = _match(ds, ev["id"], mid2)
    assert m2["status"] == "completed"
    assert "approval_override" not in m2["scoring_data"]["referee_meta"]["head"]
