"""
Oturum ile turnuva hesabının uyumu (27.12.2026 giriş döngüsü düzeltmesi).

Hesaplar turnuvaya bağlıdır; çerezde ise yalnız kullanıcı adı durur. Başka turnuvaya
geçilince ya da hesap silinince:
- Giriş ekranı ile ana sayfa birbirine yönlendirmez, nedeni yazan giriş ekranı açılır.
- Böyle oturum hiçbir uca giremez; yönetici işlemi de yapamaz.
- Oturum silinmez: turnuva geri alınırsa kullanıcı yeniden giriş yapmadan sürdürür.

Gerçek veritabanına dokunmaz; her test geçici klasörde çalışır.
"""

import pytest

from tests.test_game_event_flow import GD, _build_app_on_temp_db, _client, _new_event
from tests.test_roles_and_award_privacy import _as

NOT_IN_EVENT = "hesabı bu turnuvada yok"
NO_EVENT = "Seçili turnuva yok"


@pytest.fixture()
def two_events():
    """Prova turnuvasında hesaplar var; sonra açılan asıl turnuva seçili ve hesabı yok."""
    app, ds = _build_app_on_temp_db()
    admin = _client(app)
    rehearsal = _new_event(admin, "PROVA", GD)["id"]
    for name in ("tg_hakem_1", "tg_skor_tutucu", "tg_etkinlik_yoneticisi"):
        ds.create_user(name, "deneme-sifre-123", name, rehearsal)
    real = _new_event(admin, "ASIL", GD)["id"]
    return app, ds, rehearsal, real


def _follow(client, url, limit=5):
    """Yönlendirmeleri izler; (son adres, yanıt) döndürür. Döngü varsa test düşer."""
    trail = [url]
    for _ in range(limit):
        r = client.get(url)
        if r.status_code not in (301, 302):
            return url, r
        url = r.headers["Location"]
        trail.append(url)
    raise AssertionError("Yönlendirme döngüsü: " + " -> ".join(trail))


def _pages(app):
    """Giriş gerektiren sayfaların tümü (seyirciye açık olanlar ve parametreli adresler dışında)."""
    skip = ("/api/", "/static/", "/js/", "/logout", "/audience", "/playoff-report", "/qr/")
    return sorted({
        rule.rule for rule in app.url_map.iter_rules()
        if "GET" in rule.methods and not rule.arguments and not rule.rule.startswith(skip)
    })


def _token(ds, username, event_id):
    return next(u["login_token"] for u in ds.list_users(event_id=event_id) if u["username"] == username)


def test_account_from_other_event_sees_login_page_with_reason(two_events):
    app, _ds, _rehearsal, _real = two_events
    pages = _pages(app)
    assert {"/", "/login", "/dashboard", "/setup", "/match-control", "/referee/red"} <= set(pages)
    for user in ("tg_hakem_1", "tg_skor_tutucu", "tg_etkinlik_yoneticisi"):
        client = _as(app, user)
        for page in pages:
            end, r = _follow(client, page)
            text = r.get_data(as_text=True)
            assert (end, r.status_code) == ("/login", 200), (user, page, end)
            assert NOT_IN_EVENT in text and user in text and "ASIL" in text, (user, page)


def test_session_resumes_when_event_is_switched_back(two_events):
    app, ds, rehearsal, _real = two_events
    client = _as(app, "tg_skor_tutucu")
    assert _follow(client, "/")[0] == "/login"
    ds.set_active_event(rehearsal)
    assert _follow(client, "/")[0] == "/match-control"
    assert _follow(client, "/login")[0] == "/match-control"


def test_login_with_event_account_replaces_old_session(two_events):
    app, ds, _rehearsal, real = two_events
    ds.create_user("as_hakem_1", "asil-sifre-123", "as_hakem_1", real)
    client = _as(app, "tg_hakem_1")
    r = client.post("/login", data={"username": "as_hakem_1", "password": "asil-sifre-123"})
    assert r.status_code == 302
    end, r = _follow(client, "/")
    assert (end, r.status_code) == ("/dashboard", 200)
    assert client.get("/api/user/role").get_json()["username"] == "as_hakem_1"


def test_deleted_account_and_missing_event_do_not_loop(two_events):
    app, ds, rehearsal, _real = two_events
    ds.set_active_event(rehearsal)
    client = _as(app, "tg_hakem_1")
    assert _follow(client, "/")[0] == "/dashboard"
    ds.delete_user("tg_hakem_1")
    end, r = _follow(client, "/")
    assert end == "/login" and NOT_IN_EVENT in r.get_data(as_text=True)

    for event in ds.get_events():
        ds.delete_event(event["id"])
    end, r = _follow(client, "/")
    assert end == "/login" and NO_EVENT in r.get_data(as_text=True)
    # Yönetici hesabı turnuvaya bağlı değildir; seçili turnuva yokken de girer
    assert _follow(_client(app), "/")[0] == "/select-event"


def test_account_from_other_event_has_no_api_access(two_events):
    app, ds, _rehearsal, real = two_events
    client = _as(app, "tg_hakem_1")
    event_count = len(ds.get_events())
    calls = [
        ("get", "/api/user/role", None), ("get", "/api/users", None), ("get", "/api/users/qr", None),
        ("get", "/api/referee/active-match", None), ("post", "/api/referee/score/update", {}),
        ("post", "/api/match-control/start", {}),
        # Yönetici işlemleri: hesabı olmayan oturum bu denetimi geçebiliyordu
        ("post", "/api/users", {"username": "yeni", "password": "x", "role": "admin"}),
        ("post", "/api/users/delete_all", {}), ("delete", "/api/users", None),
        ("post", "/api/admin/reset-event", {}), ("delete", "/api/events", None),
    ]
    for method, url, body in calls:
        r = getattr(client, method)(url, **({"json": body} if body is not None else {}))
        assert r.status_code == 401, (method, url, r.status_code)
    assert [u["username"] for u in ds.list_users(event_id=real)] == ["admin"]
    assert len(ds.get_events()) == event_count


def test_qr_card_of_other_event(two_events):
    app, ds, rehearsal, real = two_events
    ds.create_user("as_hakem_1", "asil-sifre-123", "as_hakem_1", real)
    old_card = "/qr/" + _token(ds, "tg_hakem_1", rehearsal)
    new_card = "/qr/" + _token(ds, "as_hakem_1", real)

    end, r = _follow(app.test_client(), old_card)
    text = r.get_data(as_text=True)
    assert r.status_code == 200 and end == old_card
    assert NOT_IN_EVENT in text and "tg_hakem_1" in text

    client = app.test_client()
    assert _follow(client, new_card)[0] == "/dashboard"
    # Eski kart, açık oturumu bozmaz
    _follow(client, old_card)
    assert client.get("/api/user/role").get_json()["username"] == "as_hakem_1"


def test_no_role_gets_stuck_on_any_page(two_events):
    """Seçili turnuvadaki her hesap her sayfada bir yere varır (yetkisi yoksa ana ekranına)."""
    app, ds, _rehearsal, real = two_events
    ds.create_default_role_users(real)
    # Rol alanı serbest metindir: ana sayfası da geri çeviren yazımlar kendine yönlenmemeli
    for role in ("jüri", "juri_danışmanı", "inspector", "baş_müfettiş", "bilinmeyen"):
        ds.create_user("elle_" + role, "deneme-sifre-123", role, real)
    pages = _pages(app)
    users = [u["username"] for u in ds.list_users(event_id=real)]
    assert len(users) > 20
    for user in users:
        client = _as(app, user)
        for page in pages:
            end, r = _follow(client, page)
            assert r.status_code == 200 and end != "/login", (user, page, end, r.status_code)
