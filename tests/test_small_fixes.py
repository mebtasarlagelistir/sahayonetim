"""
Küçük hata düzeltmeleri (27.12.2026).

- "Robot Yok" yüzünden yedek sayılan takım, maç yeniden başlatılınca hazırsa yedek kalmaz.
- Geri Dönüştür'de final maçları yalnız çift eleme kurulur; tek eleme önerilmez ve gösterilmez.
- Törende son ödülden sonraki "Sonraki Adım" töreni bitirir.
- Ekranlarda yabancı program adları (FTA, CSA, FRC, Teleop) yazmaz.

Gerçek veritabanına dokunmaz; her test geçici klasörde çalışır.
"""

import re
from pathlib import Path

import pytest

from tests.test_game_event_flow import (
    GD, IS, READY, _build_app_on_temp_db, _client, _match, _new_event, _play, _qual, _start, _teams,
    fresh_match_state,  # noqa: F401  (fixture)
)

ROOT = Path(__file__).resolve().parent.parent
NO_SHOW = {"red": {"r1": "ready", "r2": "ry"}, "blue": {"r1": "ready", "r2": "ready"}}


def _event(name, game, teams=4):
    app, ds = _build_app_on_temp_db()
    client = _client(app)
    ev = _new_event(client, name, game)
    _teams(ds, teams)
    return client, ds, ev


def _stop(client, match_id):
    r = client.post("/api/match-control/stop", json={"match_id": match_id, "match_source": "schedule"})
    assert r.status_code == 200, r.get_data(as_text=True)


# ------------------------------------------------------------- "Robot Yok" (eski oyun)
def test_no_show_mark_does_not_outlive_aborted_start(fresh_match_state):  # noqa: F811
    client, ds, ev = _event("IS İptal", IS)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    _start(client, mid, NO_SHOW)
    assert _match(ds, ev["id"], mid)["surrogate_teams"] == ["101"]
    _stop(client, mid)

    red = {"teleop_bent1_own": 5}
    _play(client, mid, red, {}, statuses=READY, complete_body={
        "red_score": 10, "blue_score": 0, "scoring_data": {"red": red, "blue": {}}})
    assert _match(ds, ev["id"], mid)["surrogate_teams"] == []
    ranks = {r["team"] for r in client.get("/api/match-schedule/rankings").get_json()["rankings"]}
    assert ranks == {"100", "101", "102", "103"}


def test_no_show_mark_is_cleared_by_match_reset(fresh_match_state):  # noqa: F811
    client, ds, ev = _event("IS Sıfırla", IS)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    red = {"teleop_bent1_own": 5}
    _play(client, mid, red, {}, statuses=NO_SHOW, complete_body={
        "red_score": 10, "blue_score": 0, "scoring_data": {"red": red, "blue": {}}})
    # Skor düzeltmesi yedek bilgisini silmez
    r = client.post("/api/match-control/score", json={
        "match_id": mid, "match_source": "schedule", "red_score": 12, "blue_score": 0,
        "scoring_data": {"red": red, "blue": {}}})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert _match(ds, ev["id"], mid)["surrogate_teams"] == ["101"]

    r = client.post("/api/match-control/reset-match", json={"match_id": mid, "match_source": "schedule"})
    assert r.status_code == 200, r.get_data(as_text=True)
    assert _match(ds, ev["id"], mid)["surrogate_teams"] == []
    _start(client, mid, READY)
    assert _match(ds, ev["id"], mid)["surrogate_teams"] == []


def test_planned_surrogate_is_kept(fresh_match_state):  # noqa: F811
    """Çizelgede yedek yazılan takım, "Robot Yok" yapılıp geri alınsa da yedek kalır."""
    client, ds, ev = _event("IS Yedek", IS)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    ds.update_match(match_id=mid, surrogate_teams=["101", "102"])
    both = {"red": {"r1": "ry", "r2": "ry"}, "blue": {"r1": "ready", "r2": "ready"}}
    _start(client, mid, both)
    assert sorted(_match(ds, ev["id"], mid)["surrogate_teams"]) == ["100", "101", "102"]
    _stop(client, mid)
    _start(client, mid, READY)
    assert sorted(_match(ds, ev["id"], mid)["surrogate_teams"]) == ["101", "102"]


# -------------------------------------------------------------- final maçları
def test_geri_donustur_has_no_single_elimination():
    client, ds, ev = _event("GD Final", GD, teams=12)
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    _play(client, mid, {"teleop_gdt": 5}, {"teleop_gdt": 2})

    page = client.get("/api/setup/step/playoff").get_data(as_text=True)
    assert "generate_final_matches" not in page and "tek eleme" not in page
    for field in ("generate_double_elim", "final_start_date", "final_start_time", "final_field_number",
                  "final_cycle_minutes", "final_clear_existing", "view_final_rankings"):
        assert f'id="{field}"' in page, field

    when = {"start_date": "2027-01-21", "start_time": "14:00"}
    r = client.post("/api/match-schedule/generate-finals", json=when)
    assert r.status_code == 400 and "çift eleme" in r.get_json()["error"]
    assert ds.get_match_schedule(event_id=ev["id"], match_type="final") == []

    # Maçlar kurulmadan seyirciye tek eleme tablosu gitmez; sıralama raporda kalır
    data = client.get("/api/public/playoff-bracket").get_json()
    assert data["ok"] and data["bracket_rounds"] == [] and data["bracket_matches"] == []
    assert data["message"] == "Playoff maçları henüz oluşturulmadı."
    assert data["rankings"] and data["bracket_info"]["format"] == "double_elimination_6"

    alliances = [[str(100 + 2 * i), str(101 + 2 * i)] for i in range(6)]
    r = client.post("/api/match-schedule/generate-finals", json={**when, "alliances": alliances})
    assert r.status_code == 200 and r.get_json()["created_count"] == 11
    data = client.get("/api/public/playoff-bracket").get_json()
    assert data["bracket_info"]["num_matches"] == 11 and data["message"] == ""


def test_legacy_game_keeps_single_elimination():
    client, ds, ev = _event("IS Final", IS, teams=8)
    for n, i in enumerate((0, 4), start=1):
        mid = _qual(ds, ev["id"], n, [str(100 + i), str(101 + i)], [str(102 + i), str(103 + i)])
        _play(client, mid, {"teleop_bent1_own": 5}, {}, complete_body={
            "red_score": 10, "blue_score": 0, "scoring_data": {"red": {"teleop_bent1_own": 5}, "blue": {}}})
    page = client.get("/api/setup/step/playoff").get_data(as_text=True)
    assert 'id="generate_final_matches"' in page and 'id="final_max_teams"' in page
    preview = client.get("/api/public/playoff-bracket").get_json()
    assert preview["bracket_rounds"] and preview["bracket_info"]["format"] == "single_elimination"
    r = client.post("/api/match-schedule/generate-finals",
                    json={"start_date": "2027-01-21", "start_time": "14:00"})
    assert r.status_code == 200 and r.get_json()["created_count"] > 0


# ---------------------------------------------------------------------- tören
def test_next_step_after_last_award_ends_ceremony():
    client, _ds, _ev = _event("GD Tören", GD)
    winners = [{"award_name": name, "winner_team_number": team, "winner_team_name": "T",
                "jury_note": "not", "presentation_order": order}
               for order, (name, team) in enumerate((("Kalite Ödülü", "101"), ("Kontrol Ödülü", "102")))]
    assert client.post("/api/award-winners", json=winners).status_code == 200
    assert client.post("/api/ceremony/start").status_code == 200

    steps = []
    for _ in range(6):
        r = client.post("/api/ceremony/next")
        assert r.status_code == 200, r.get_data(as_text=True)
        steps.append((r.get_json().get("is_active"), r.get_json().get("current_step")))
    assert steps == [
        (True, "showing_note"), (True, "showing_winner"),
        (True, "showing_award"), (True, "showing_note"), (True, "showing_winner"),
        (False, "idle"),  # son ödülden sonra: tören bitti
    ]
    assert client.get("/api/ceremony/state").get_json()["is_active"] is False
    r = client.post("/api/ceremony/next")
    assert r.status_code == 400 and r.get_json()["error"] == "Tören aktif değil"


def test_repeated_next_request_does_not_skip_a_step():
    """Yanıtı kaybolan istek kendiliğinden yinelenir; kazanan jüri notu atlanarak açıklanmaz."""
    client, _ds, _ev = _event("GD Yineleme", GD)
    winners = [{"award_name": "Kalite Ödülü", "winner_team_number": "101", "winner_team_name": "T",
                "jury_note": "not", "presentation_order": 0}]
    assert client.post("/api/award-winners", json=winners).status_code == 200
    award_id = client.post("/api/ceremony/start").get_json()["current_award"]["id"]
    body = {"from_award_id": award_id, "from_step": "showing_award"}
    for _ in range(2):
        r = client.post("/api/ceremony/next", json=body)
        assert r.status_code == 200, r.get_data(as_text=True)
        data = r.get_json()
        assert (data["is_active"], data["current_step"], data["current_award"]["id"]) == (True, "showing_note", award_id)
    assert client.get("/api/public/ceremony").get_json()["current_award"]["winner_team_number"] is None
    body["from_step"] = "showing_note"
    assert client.post("/api/ceremony/next", json=body).get_json()["current_step"] == "showing_winner"


def test_saving_playoff_settings_keeps_event_details():
    client, ds, _ev = _event("IS Kayıt", IS)
    full = {"name": "IS Kayıt", "code": "KYT", "location": {"venue": "Salon"},
            "dates": {"start": "2027-01-20", "end": "2027-01-21"}, "format": {"fields": 2, "divisions": ["Lise"]}}
    assert client.post("/api/event", json=full).status_code == 200
    r = client.post("/api/event", json={"playoff": {"max_teams": 8, "teams_per_alliance": 2}})
    assert r.status_code == 200, r.get_data(as_text=True)
    ev = ds.get_event()
    assert ev["playoff"]["max_teams"] == 8 and ev["code"] == "KYT" and ev["location"]["venue"] == "Salon"
    assert ev["dates"]["start"] == "2027-01-20" and ev["format"]["fields"] == 2 and ev["format"]["divisions"] == ["Lise"]


# ---------------------------------------------------------------------- adlar
@pytest.mark.parametrize("path", sorted((ROOT / "templates").rglob("*.html")), ids=lambda p: p.name)
def test_pages_do_not_show_foreign_program_names(path):
    html = re.sub(r"<!--.*?-->|{#.*?#}|<script.*?</script>|<style.*?</style>", "", path.read_text(encoding="utf-8"), flags=re.S)
    text = re.sub(r"<[^>]+>", " ", html)
    found = re.findall(r"\b(?:FTA|CSA|FTC|FRC|FIRST|Teleop)\b", text)
    assert not found, found


def test_head_referee_sections_match_dashboard_titles():
    """Baş Hakem'in bölüm listesi başlık metnine göre süzülür; ad iki yerde de aynı olmalı."""
    titles = re.findall(r"<h2>(.*?)</h2>", (ROOT / "templates/dashboard.html").read_text(encoding="utf-8"))
    script = (ROOT / "static/js/dashboard.js").read_text(encoding="utf-8")
    assert "Saha Teknik Danışmanı Araçları" in titles
    assert '"Saha Teknik Danışmanı Araçları"' in script
