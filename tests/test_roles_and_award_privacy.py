"""
Rol yetkileri ve ödül gizliliği (24.12.2026 taraması sonrası düzeltmeler).

- Saha ve pit yöneticisi Baş Hakem / Baş Robot Müfettişi onayı veremez, kurulum yapamaz.
- Hakem ve müfettiş hesapları maç başlatamaz, teftiş kapısını aşamaz.
- Skor Tutucu hesabı Maç Kontrol'ü kullanır, kurulum yapamaz.
- Jüri üyeleri ödül yazamaz; Jüri Danışmanı yazar.
- Ödül kazananı ve jüri notu törende açıklanana kadar açık uçlardan okunamaz.

Gerçek veritabanına dokunmaz; her test geçici klasörde çalışır.
"""

import pytest

from tests.test_game_event_flow import GD, _build_app_on_temp_db, _client, _new_event, _qual, _teams


def _as(app, username):
    client = app.test_client()
    with client.session_transaction() as s:
        s["user"] = username
    return client


@pytest.fixture()
def gd_event():
    app, ds = _build_app_on_temp_db()
    admin = _client(app)
    ev = _new_event(admin, "GD Yetki", GD)
    _teams(ds, 4)
    roles = [
        "tg_saha_yoneticisi_1", "tg_skor_tutucu", "tg_pit_yoneticisi", "tg_hakem_1", "tg_bas_hakem",
        "tg_mufettis_1", "tg_bas_mufettis", "tg_juri_1", "tg_juri_danismani", "tg_seremoni_1",
        "tg_etkinlik_yoneticisi",
    ]
    for name in roles:
        ds.create_user(name, "deneme-sifre-123", name, ev["id"])
    match_id = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    return app, ds, ev, match_id


def _status(client, method, url, **kwargs):
    return getattr(client, method)(url, **kwargs).status_code


def test_approvals_only_by_head_roles(gd_event):
    app, _ds, _ev, match_id = gd_event
    approve = {"match_id": match_id, "match_source": "schedule"}
    for user in ("tg_saha_yoneticisi_1", "tg_pit_yoneticisi", "tg_skor_tutucu", "tg_hakem_1"):
        assert _status(_as(app, user), "post", "/api/referee/approve", json=approve) == 403, user
        assert _status(_as(app, user), "post", "/api/inspection-checklist/100/approve", json={}) == 403, user
    assert _status(_as(app, "tg_bas_hakem"), "post", "/api/referee/approve", json=approve) != 403
    assert _status(_as(app, "tg_bas_mufettis"), "post", "/api/inspection-checklist/100/approve", json={}) != 403


def test_match_control_only_for_match_operators(gd_event):
    app, _ds, _ev, match_id = gd_event
    body = {"match_id": match_id, "match_source": "schedule"}
    override = {"match_id": match_id, "reason": "deneme gerekçesi"}
    for user in ("tg_hakem_1", "tg_bas_hakem", "tg_mufettis_1", "tg_bas_mufettis", "tg_pit_yoneticisi",
                 "tg_juri_1", "tg_seremoni_1"):
        client = _as(app, user)
        assert _status(client, "post", "/api/match-control/start", json=body) == 403, user
        assert _status(client, "post", "/api/inspection-checklist/match-override", json=override) == 403, user
    for user in ("tg_skor_tutucu", "tg_saha_yoneticisi_1", "tg_etkinlik_yoneticisi"):
        client = _as(app, user)
        assert _status(client, "post", "/api/inspection-checklist/match-override", json=override) != 403, user
        assert _status(client, "post", "/api/match-control/stop", json=body) != 403, user


def test_setup_only_for_event_manager(gd_event):
    app, _ds, _ev, match_id = gd_event
    for user in ("tg_saha_yoneticisi_1", "tg_skor_tutucu", "tg_pit_yoneticisi", "tg_hakem_1", "tg_mufettis_1"):
        client = _as(app, user)
        assert _status(client, "post", "/api/teams", json=[]) == 403, user
        assert _status(client, "post", "/api/users/defaults", json={}) == 403, user
        assert _status(client, "post", "/api/events", json={"name": "X"}) == 403, user
        assert _status(client, "get", "/api/setup/step/accounts") == 403, user
    # Saha yöneticisi etkinlik günü çizelge işlerini yapar; Skor Tutucu yapamaz
    field = _as(app, "tg_saha_yoneticisi_1")
    assert _status(field, "get", "/api/setup/step/match-schedule") == 200
    assert _status(field, "put", f"/api/match-schedule/{match_id}", json={"match_time": "10:05"}) != 403
    assert _status(_as(app, "tg_skor_tutucu"), "put", f"/api/match-schedule/{match_id}",
                   json={"match_time": "10:06"}) == 403
    assert _status(_as(app, "tg_etkinlik_yoneticisi"), "get", "/api/setup/step/accounts") == 200


def test_landing_pages(gd_event):
    app, _ds, _ev, _m = gd_event
    expected = {
        "tg_skor_tutucu": "/match-control",
        "tg_pit_yoneticisi": "/pit-admin",
        "tg_mufettis_1": "/inspection-checklist",
    }
    for user, path in expected.items():
        # Kurulum sayfası yalnız kurulum yetkisi olanlara; diğerleri kendi ana sayfasına döner
        r = _as(app, user).get("/head-referee")
        assert r.status_code == 302 and r.headers["Location"].endswith(path), (user, r.headers.get("Location"))
    # Girişten sonra: tek ekranla çalışan roller kendi ekranına, diğerleri ana sayfaya gider
    home = {
        "tg_skor_tutucu": "/match-control", "tg_mufettis_1": "/inspection-checklist",
        "tg_hakem_1": "/dashboard", "tg_bas_hakem": "/dashboard", "tg_bas_mufettis": "/dashboard",
        "tg_saha_yoneticisi_1": "/dashboard", "tg_juri_1": "/dashboard",
    }
    for user, path in home.items():
        r = _as(app, user).get("/")
        assert r.status_code == 302 and r.headers["Location"].endswith(path), (user, r.headers.get("Location"))
    # İttifakı belli olmayan panel puanları kırmızıya yazıyordu: hakem ana sayfadan panel seçer
    r = _as(app, "tg_hakem_1").get("/referee-panel")
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")
    # Eski Geçti/Kaldı ekranı dijital listeye yönlenir
    r = _as(app, "tg_mufettis_1").get("/inspection-progress")
    assert r.status_code == 302 and r.headers["Location"].endswith("/inspection-checklist")


def test_award_writes_and_suggestions(gd_event):
    app, _ds, _ev, _m = gd_event
    winner = [{"award_name": "Kalite Ödülü", "winner_team_number": "101", "winner_team_name": "T1",
               "jury_note": "gizli not", "presentation_order": 3}]
    assert _status(_as(app, "tg_juri_1"), "post", "/api/award-winners", json=winner) == 403
    assert _status(_as(app, "tg_saha_yoneticisi_1"), "post", "/api/award-winners", json=winner) == 403
    assert _status(_as(app, "tg_hakem_1"), "get", "/api/award-winners") == 403
    assert _status(_as(app, "tg_juri_danismani"), "post", "/api/award-winners", json=winner) == 200
    assert _status(_as(app, "tg_juri_danismani"), "get", "/award-assignment") == 200
    assert _status(_as(app, "tg_juri_1"), "get", "/api/awards/suggestions") == 200
    assert _status(_as(app, "tg_hakem_1"), "get", "/api/awards/suggestions") == 403
    # Seremoni hesabı töreni yürütürken seyirci ekranını tören görünümüne alabilir
    assert _status(_as(app, "tg_seremoni_1"), "post", "/api/screens/settings",
                   json={"active_view": "ceremony"}) != 403


def test_award_winner_hidden_until_announced(gd_event):
    app, _ds, _ev, _m = gd_event
    anon = app.test_client()
    winner = [{"award_name": "Kalite Ödülü", "winner_team_number": "101", "winner_team_name": "T1",
               "jury_note": "gizli not", "presentation_order": 0}]
    assert _status(_as(app, "tg_juri_danismani"), "post", "/api/award-winners", json=winner) == 200
    assert anon.get("/api/public/award-winners").get_json() == []

    ceremony = _as(app, "tg_seremoni_1")
    assert ceremony.post("/api/ceremony/start").status_code == 200
    award = anon.get("/api/public/ceremony").get_json()["current_award"]
    assert award["award_name"] == "Kalite Ödülü"
    assert award["winner_team_number"] is None and award["jury_note"] is None

    assert ceremony.post("/api/ceremony/next").status_code == 200  # jüri notu
    award = anon.get("/api/public/ceremony").get_json()["current_award"]
    assert award["jury_note"] == "gizli not" and award["winner_team_number"] is None
    assert anon.get("/api/public/award-winners").get_json() == []

    assert ceremony.post("/api/ceremony/next").status_code == 200  # kazanan
    award = anon.get("/api/public/ceremony").get_json()["current_award"]
    assert award["winner_team_number"] == "101"
    public = anon.get("/api/public/award-winners").get_json()
    assert [w["winner_team_number"] for w in public] == ["101"]


def test_default_accounts_include_score_keeper(gd_event):
    _app, ds, _ev, _m = gd_event
    created = ds.create_default_role_users()
    assert any(u["username"].endswith("_skor_tutucu") for u in created)
