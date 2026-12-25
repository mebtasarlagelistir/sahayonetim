"""
Robot teftiş kontrol listesi (Flask test client, geçici veritabanı).

Kapsam:
- Geri Dönüştür kontrol listesi: 7 kategori, 35 madde; İstanbul ve Su'da liste yok.
- Değerlendirme: bütün maddeler uygun → GEÇTİ; "H" ya da sınır dışı ölçüm → GEÇMEDİ;
  "Yok" yalnız robotta bulunmayabilen donanımda.
- Akış: otomatik kayıt → bitir → Baş Robot Müfettişi onayı → yeniden teftiş.
- Yetki: hakem hesabı teftiş kaydı yazamaz; onayı yalnız baş müfettiş verir.
- Maç kapısı: dijital liste kullanılıyorsa teftişten geçmemiş takımla resmi maç
  başlamaz; Baş Hakem kararı (gerekçe) ile başlar; liste hiç kullanılmıyorsa kapı yok.

Çalıştırma: python -m pytest tests/test_inspection_checklist.py -q
"""

from src.core import inspection_checklist as checklist
from src.core.games import get_game
from tests.test_game_event_flow import GD, IS, READY, _build_app_on_temp_db, _client, _new_event, _qual, _teams

API = "/api/inspection-checklist"


def _definition():
    return get_game(GD).inspection_checklist()


def _all_ok(definition, **overrides):
    items = {item["id"]: {"status": "E"} for _cat, item in checklist.iter_items(definition)}
    for item_id, status in overrides.items():
        items[item_id.replace("_", ".")] = {"status": status}
    return items


def _login(app, user):
    client = app.test_client()
    with client.session_transaction() as s:
        s["user"] = user
    return client


def _setup():
    app, ds = _build_app_on_temp_db()
    admin = _client(app)
    ev = _new_event(admin, "GD Teftiş", GD)
    _teams(ds, 12)
    for user, role in (("muf1", "mufettis_1"), ("basmuf", "bas_mufettis"), ("hakem1", "hakem_1")):
        assert admin.post("/api/users", json={"username": user, "password": "x-123456", "role": role}).status_code == 200
    return app, ds, admin, ev


# ------------------------------------------------------------------ tanım ve değerlendirme
def test_definition_matches_inspection_sheet():
    definition = _definition()
    assert [c["title"] for c in definition["categories"]] == [
        "Boyut ve Başlangıç", "Mekanik ve Güvenlik", "Elektrik ve Enerji", "Aktüatörler",
        "Kontrol ve Haberleşme", "İşaretleme ve Kimlik", "Genel ve Etik",
    ]
    assert [len(c["items"]) for c in definition["categories"]] == [3, 4, 10, 6, 7, 3, 2]
    ids = [item["id"] for _c, item in checklist.iter_items(definition)]
    assert len(ids) == 35 and len(set(ids)) == 35
    assert {i["id"] for _c, i in checklist.iter_items(definition) if i.get("na_allowed")} == {"3.7", "4.6", "5.7"}
    assert {m["item"] for m in definition["measurements"]} <= set(ids)
    assert get_game(IS).inspection_checklist() is None


def test_evaluation_rules():
    definition = _definition()
    ev = checklist.evaluate(definition, _all_ok(definition), {})
    assert ev["can_pass"] and ev["suggested_result"] == "passed" and ev["answered"] == 35

    ev = checklist.evaluate(definition, _all_ok(definition, **{"2_1": "H"}), {})
    assert ev["failed_items"] == ["2.1"] and ev["suggested_result"] == "failed"

    # "Yok" yalnız na_allowed maddede geçerli; başka maddede işaretsiz sayılır
    ev = checklist.evaluate(definition, _all_ok(definition, **{"4_6": "U", "1_1": "U"}), {})
    assert ev["unanswered"] == ["1.1"] and not ev["can_pass"]

    # Ölçüm eşikleri: 0,9 Ω kabul, 0,89 değil; tork ÷ hız 310 kabul, 311 değil
    ok = {"motor_min_ohm": "0,9", "servo_max_ratio": 310, "motor_count": 8, "size_mm": 460, "fuse_a": 20}
    assert checklist.evaluate(definition, _all_ok(definition), ok)["can_pass"]
    ev = checklist.evaluate(definition, _all_ok(definition), {"motor_min_ohm": 0.89, "servo_max_ratio": 311})
    assert {v["id"] for v in ev["violations"]} == {"motor_min_ohm", "servo_max_ratio"}
    assert ev["conflicts"] == ["4.1", "4.2"] and ev["suggested_result"] == "failed"


# ------------------------------------------------------------------ akış
def test_inspection_flow_finish_approve_reopen():
    app, ds, admin, ev = _setup()
    definition = _definition()
    inspector, head = _login(app, "muf1"), _login(app, "basmuf")

    assert inspector.get(f"{API}/definition").get_json()["available"] is True
    overview = inspector.get(API).get_json()
    assert overview["counts"]["not_started"] == 12 and overview["gate_active"] is False

    # Kısmi kayıt: teftiş sürüyor
    r = inspector.put(f"{API}/100", json={"items": {"1.1": {"status": "E"}, "1.2": {"status": "H", "note": "Destek gerekiyor"}}})
    assert r.status_code == 200, r.get_data(as_text=True)
    body = r.get_json()
    assert body["summary"]["result"] == "in_progress" and body["summary"]["answered"] == 2
    assert body["summary"]["inspector"] == "muf1"

    # Eksik maddeyle bitirilemez
    r = inspector.post(f"{API}/100/finish")
    assert r.status_code == 400 and "1.3" in r.get_json()["error"]

    # Bütün maddeler işaretli, biri "H" → GEÇMEDİ
    assert inspector.put(f"{API}/100", json={"items": _all_ok(definition, **{"1_2": "H"})}).status_code == 200
    body = inspector.post(f"{API}/100/finish").get_json()
    assert body["summary"]["result"] == "failed" and body["summary"]["failed_items"] == ["1.2"]
    # Bitmiş teftiş değiştirilemez; GEÇMEDİ onaylanamaz
    assert inspector.put(f"{API}/100", json={"items": {"1.2": {"status": "E"}}}).status_code == 409
    assert head.post(f"{API}/100/approve", json={}).status_code == 400

    # Yeniden teftiş → düzelt → GEÇTİ → onay
    body = inspector.post(f"{API}/100/reopen").get_json()
    assert body["summary"]["result"] == "in_progress" and body["summary"]["attempt"] == 2
    assert inspector.put(f"{API}/100", json={"items": {"1.2": {"status": "E"}}}).status_code == 200
    body = inspector.post(f"{API}/100/finish").get_json()
    assert body["summary"]["result"] == "passed" and not body["summary"]["approved"]
    assert [h["result"] for h in body["record"]["history"]] == ["failed", "passed"]

    assert inspector.post(f"{API}/100/approve", json={}).status_code == 403  # müfettiş onay veremez
    body = head.post(f"{API}/100/approve", json={}).get_json()
    assert body["summary"]["approved"] and body["summary"]["approved_by"] == "basmuf"

    counts = inspector.get(API).get_json()["counts"]
    assert counts["passed"] == 1 and counts["approved"] == 1 and counts["not_started"] == 11

    # Seyirci/takip paneli verisi kontrol listesinden beslenir
    public = app.test_client().get("/api/public/inspection-status").get_json()
    assert public["checklist"]["100"]["result"] == "passed" and public["checklist"]["101"]["result"] is None

    # Yeniden teftiş onayı kaldırır
    body = inspector.post(f"{API}/100/reopen").get_json()
    assert not body["summary"]["approved"] and body["summary"]["attempt"] == 3


def test_measurement_conflict_blocks_finish():
    app, ds, admin, ev = _setup()
    definition = _definition()
    inspector = _login(app, "muf1")
    r = inspector.put(f"{API}/101", json={"items": _all_ok(definition), "measurements": {"motor_min_ohm": "0,7"}})
    assert r.status_code == 200 and r.get_json()["evaluation"]["conflicts"] == ["4.1"]
    r = inspector.post(f"{API}/101/finish")
    assert r.status_code == 400 and "4.1" in r.get_json()["error"]
    # Madde "H" yapılınca teftiş GEÇMEDİ olarak biter
    inspector.put(f"{API}/101", json={"items": {"4.1": {"status": "H"}}})
    assert inspector.post(f"{API}/101/finish").get_json()["summary"]["result"] == "failed"
    # Ölçüm boş gönderilince silinir
    inspector.post(f"{API}/101/reopen")
    body = inspector.put(f"{API}/101", json={"measurements": {"motor_min_ohm": ""}}).get_json()
    assert body["record"]["measurements"] == {} and body["evaluation"]["violations"] == []


def test_roles_and_legacy_game():
    app, ds, admin, ev = _setup()
    referee = _login(app, "hakem1")
    assert referee.put(f"{API}/100", json={"items": {"1.1": {"status": "E"}}}).status_code == 403
    assert referee.get("/inspection-checklist").status_code in (302, 403)
    assert _login(app, "muf1").get("/inspection-checklist").status_code == 200
    assert _login(app, "muf1").put(f"{API}/999999", json={"items": {}}).status_code == 404

    # İstanbul ve Su turnuvasında dijital liste yok; eski takip aynen
    _new_event(admin, "IS Teftiş", IS)
    assert admin.get(f"{API}/definition").get_json() == {"available": False}
    assert admin.get(API).status_code == 404
    assert "checklist" not in app.test_client().get("/api/public/inspection-status").get_json()


# ------------------------------------------------------------------ maç kapısı
def test_match_gate_and_head_referee_override():
    app, ds, admin, ev = _setup()
    definition = _definition()
    inspector = _login(app, "muf1")
    mid = _qual(ds, ev["id"], 1, ["100", "101"], ["102", "103"])
    start = {"match_id": mid, "match_source": "schedule", "team_statuses": READY}

    # Dijital liste hiç kullanılmadıysa kapı yok
    check = admin.get(f"{API}/match-check?match_id={mid}&source=schedule").get_json()
    assert check["gate_active"] is False
    assert admin.post("/api/match-control/start", json=start).status_code == 200
    assert admin.post("/api/match-control/reset-active", json={}).status_code == 200

    # Üç takım geçti, 103 teftişe girmedi
    for team in ("100", "101", "102"):
        inspector.put(f"{API}/{team}", json={"items": _all_ok(definition)})
        assert inspector.post(f"{API}/{team}/finish").get_json()["summary"]["result"] == "passed"

    # Teftişi geçmek yetmez: Baş Robot Müfettişi onayı da gerekir
    url = f"{API}/match-check?match_id={mid}&source=schedule&red_statuses=ready,ready&blue_statuses=ready,ready"
    check = admin.get(url).get_json()
    assert [b["team"] for b in check["blocked"]] == ["100", "101", "102", "103"]
    assert "Baş Robot Müfettişi onayı yok" in check["message"]
    head = _login(app, "basmuf")
    for team in ("100", "101", "102"):
        assert head.post(f"{API}/{team}/approve", json={}).status_code == 200

    check = admin.get(url).get_json()
    assert check["gate_active"] and [b["team"] for b in check["blocked"]] == ["103"]
    r = admin.post("/api/match-control/start", json=start)
    assert r.status_code == 400 and r.get_json()["inspection_blocked"][0]["team"] == "103"

    # 103 "Robot Yok" işaretlenirse sahaya çıkmaz; kapı engellemez
    no_show = {"red": READY["red"], "blue": {"r1": "ready", "r2": "ry"}}
    check = admin.get(f"{API}/match-check?match_id={mid}&source=schedule&red_statuses=ready,ready&blue_statuses=ready,ry").get_json()
    assert check["blocked"] == []
    assert blocked_none(ds, ev["id"], mid, no_show)

    # Baş Hakem kararı: gerekçesiz olmaz; gerekçeyle kaydedilir ve maç başlar
    assert admin.post(f"{API}/match-override", json={"match_id": mid, "reason": ""}).status_code == 400
    r = admin.post(f"{API}/match-override", json={"match_id": mid, "reason": "Baş Hakem kararı: teftiş maç sonrası", "team_statuses": READY})
    assert r.status_code == 200 and r.get_json()["override"]["teams"] == ["103"]
    assert admin.post("/api/match-control/start", json=start).status_code == 200

    # Karar kaydı etkinlik formu kaydedilince silinmez
    event = admin.get("/api/event").get_json()
    event["inspection_overrides"] = []
    assert admin.post("/api/event", json=event).status_code == 200
    assert len(admin.get("/api/event").get_json()["inspection_overrides"]) == 1


def blocked_none(ds, event_id, match_id, statuses):
    from routes.inspection_checklist import blocked_teams_for_match
    match = next(m for m in ds.get_match_schedule(event_id=event_id) if m["id"] == match_id)
    return blocked_teams_for_match(ds, event_id, match, statuses) == []
