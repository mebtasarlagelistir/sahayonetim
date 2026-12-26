"""
Giriş kartlarının (QR / login_token) gizliliği (27.12.2026).

Giriş kodu şifre yerine geçer: kodu bilen /qr/<kod> adresiyle o hesap olarak girer.
- QR listesi yalnız admin ve etkinlik yöneticisine açıktır.
- /api/users hesap adlarını ve rolleri herkese verir (Kurulum sayfası sayar), giriş
  kodunu yalnız admin ve etkinlik yöneticisine verir.
- Admin hesabının kartı yalnız admine döner; etkinlik yöneticisi onunla admin olamaz.
- Admin hesabının kartı çalışır (kod kaydedilmiyordu).

Gerçek veritabanına dokunmaz; her test geçici klasörde çalışır.
"""

from tests.test_roles_and_award_privacy import _as, gd_event  # noqa: F401  (fixture)

OTHERS = (
    "tg_saha_yoneticisi_1", "tg_skor_tutucu", "tg_pit_yoneticisi", "tg_hakem_1", "tg_bas_hakem",
    "tg_mufettis_1", "tg_bas_mufettis", "tg_juri_1", "tg_juri_danismani", "tg_seremoni_1",
)


def _all_tokens(ds, event_id):
    return {u["username"]: u["login_token"] for u in ds.list_users(event_id=event_id)}


def test_qr_list_only_for_admin_and_event_manager(gd_event):
    app, _ds, _ev, _m = gd_event
    for user in OTHERS:
        r = _as(app, user).get("/api/users/qr")
        assert r.status_code == 403, user
        assert "/qr/" not in r.get_data(as_text=True), user
    assert app.test_client().get("/api/users/qr").status_code == 401

    admin_cards = {c["username"] for c in _as(app, "admin").get("/api/users/qr").get_json()}
    assert {"admin", "tg_bas_hakem", "tg_etkinlik_yoneticisi"} <= admin_cards
    manager_cards = {c["username"] for c in _as(app, "tg_etkinlik_yoneticisi").get("/api/users/qr").get_json()}
    assert manager_cards == admin_cards - {"admin"}


def test_user_list_hides_login_tokens_from_other_roles(gd_event):
    app, ds, ev, _m = gd_event
    tokens = _all_tokens(ds, ev["id"])
    assert all(tokens.values())
    for user in OTHERS:
        for query in ("", "?include_password=1"):
            r = _as(app, user).get("/api/users" + query)
            # Kurulum sayfası hesapları sayar: liste hatasız gelir, adlar ve roller durur
            assert r.status_code == 200, user
            body = r.get_data(as_text=True)
            rows = r.get_json()
            assert {u["username"] for u in rows} == set(tokens), user
            assert all(set(u) == {"username", "role"} for u in rows), (user, rows[0])
            assert not any(token in body for token in tokens.values()), user
            assert "deneme-sifre-123" not in body, user


def test_event_manager_gets_event_tokens_but_not_admins(gd_event):
    app, ds, ev, _m = gd_event
    tokens = _all_tokens(ds, ev["id"])

    rows = {u["username"]: u for u in _as(app, "tg_etkinlik_yoneticisi").get("/api/users?include_password=1").get_json()}
    assert rows["tg_bas_hakem"]["login_token"] == tokens["tg_bas_hakem"]
    assert "login_token" not in rows["admin"]
    assert all("password" not in u for u in rows.values())  # düz şifre yalnız admine

    rows = {u["username"]: u for u in _as(app, "admin").get("/api/users?include_password=1").get_json()}
    assert rows["admin"]["login_token"] == tokens["admin"]
    assert rows["tg_bas_hakem"]["password"] == "deneme-sifre-123"


def test_stolen_card_path_is_closed(gd_event):
    """Hakem, listeden aldığı kartla Baş Hakem ya da Etkinlik Yöneticisi olabiliyordu."""
    app, ds, ev, _m = gd_event
    tokens = _all_tokens(ds, ev["id"])
    referee = _as(app, "tg_hakem_1")
    seen = referee.get("/api/users").get_data(as_text=True) + referee.get("/api/users/qr").get_data(as_text=True)
    for target in ("tg_bas_hakem", "tg_etkinlik_yoneticisi", "admin"):
        assert tokens[target] not in seen, target
    # Kartın kendisi (yazdırılıp sahibine verilen) çalışmayı sürdürür
    card = app.test_client()
    assert card.get("/qr/" + tokens["tg_bas_hakem"]).status_code == 302
    assert card.get("/api/user/role").get_json()["username"] == "tg_bas_hakem"


def test_admin_card_works_and_is_stable(gd_event):
    app, ds, ev, _m = gd_event
    with ds._get_connection() as conn:
        conn.execute("UPDATE users SET login_token = NULL WHERE username = 'admin' AND event_id IS NULL")
        conn.commit()

    def admin_card():
        cards = _as(app, "admin").get("/api/users/qr").get_json()
        return next(c["url"] for c in cards if c["username"] == "admin")

    first = admin_card()
    assert admin_card() == first  # kod kaydedildi; her istekte yenisi üretilmiyor
    assert _all_tokens(ds, ev["id"])["admin"] == first.rsplit("/", 1)[1]

    client = app.test_client()
    r = client.get("/qr/" + first.rsplit("/", 1)[1])
    assert r.status_code == 302 and not r.headers["Location"].endswith("/login")
    assert client.get("/api/user/role").get_json()["username"] == "admin"

    # Seçili turnuva yokken de (yalnız admin satırı listelenir) kod kaydedilir
    with ds._get_connection() as conn:
        conn.execute("UPDATE users SET login_token = NULL WHERE username = 'admin' AND event_id IS NULL")
        conn.commit()
    assert ds.list_users(event_id=ev["id"])[0]["login_token"] == _all_tokens(ds, ev["id"])["admin"]
