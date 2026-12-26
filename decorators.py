"""
Decorator'lar - Kimlik doğrulama ve yetkilendirme

Bu modül Flask route'ları için decorator'ları içerir.
Decorator'lar factory function olarak tanımlanmıştır,
böylece datastore ve session'a erişebilirler.
"""

from functools import wraps
from flask import jsonify, redirect, request, session, url_for


def create_decorators(datastore):
    """
    Decorator factory fonksiyonu.
    
    Args:
        datastore: DataStore instance
        
    Returns:
        dict: Decorator fonksiyonları (require_login, require_admin, require_event_manager)
    """
    
    def signed_in_role() -> str | None:
        """
        Oturumdaki hesabın seçili turnuvadaki rolü; geçerli oturum yoksa None.

        "Giriş yapılmış mı?" sorusunun tek tanımı budur. Hesaplar turnuvaya bağlıdır:
        başka turnuvaya geçilince ya da hesap silinince çerezdeki ad kalır ama hesabın
        rolü yoktur. Yalnız çereze bakan bir denetim böyle oturumu geçerli sayar; giriş
        ve ana sayfa birbirine yönlendirir.
        """
        username = session.get("user")
        if not username:
            return None
        return datastore.get_user_role(username) or None

    def _login_required_response():
        """Geçerli oturum yoksa: API için 401, sayfa için giriş ekranı."""
        if request.path.startswith("/api/"):
            return jsonify({"error": "unauthorized"}), 401
        return redirect(url_for("login"))

    def require_login(handler):
        """
        Decorator: Korumalı route'lar için kimlik doğrulama.
        
        Kullanıcı giriş yapmamışsa ya da hesabı seçili turnuvada yoksa:
        - API endpoint'leri için 401 Unauthorized döner
        - Diğer route'lar için login sayfasına yönlendirir
        
        Kullanım:
            @app.get("/protected")
            @require_login
            def protected_route():
                return "Bu sayfa korumalı"
        """
        @wraps(handler)
        def wrapper(*args, **kwargs):
            if not signed_in_role():
                return _login_required_response()
            return handler(*args, **kwargs)

        return wrapper
    
    def require_admin(handler):
        """
        Decorator: Sadece admin kullanıcıları için erişim kontrolü.
        
        Admin olmayan kullanıcılar için 403 Forbidden döner.
        
        Kullanım:
            @app.post("/api/admin-only")
            @require_login
            @require_admin
            def admin_route():
                return jsonify({"ok": True})
        """
        @wraps(handler)
        def wrapper(*args, **kwargs):
            role = signed_in_role()
            if not role:
                return _login_required_response()
            
            if role.lower() != "admin":
                if request.path.startswith("/api/"):
                    return jsonify({"error": "forbidden", "message": "Bu işlem için admin yetkisi gereklidir"}), 403
                return redirect(url_for("setup"))
            
            return handler(*args, **kwargs)
        
        return wrapper
    
    def is_event_admin(role_lower: str) -> bool:
        """Admin ya da etkinlik yöneticisi (kurulum ve tüm işlemler)."""
        return role_lower == "admin" or "etkinlik_yoneticisi" in role_lower

    def _same_event_or_forbidden(username, role_lower):
        """Admin dışındaki hesaplar yalnız kendi etkinliklerinde işlem yapar."""
        if role_lower == "admin":
            return None
        user_event_id = datastore.get_user_event_id(username)
        active_event_id = datastore.get_active_event_id()
        if user_event_id is not None and active_event_id is not None and user_event_id != active_event_id:
            if request.path.startswith("/api/"):
                return jsonify({"error": "forbidden", "message": "Bu etkinliğe erişim yetkiniz yok"}), 403
            return redirect(home_for_role(role_lower))
        return None

    def _make_role_gate(extra_substrings, description):
        """
        Admin ve etkinlik yöneticisine ek olarak rolünde extra_substrings'ten biri
        geçen hesaplara izin veren dekoratör üretir (aynı-etkinlik kontrolüyle).
        """
        def gate(handler):
            @wraps(handler)
            def wrapper(*args, **kwargs):
                role_lower = (signed_in_role() or "").lower()
                if not role_lower:
                    return _login_required_response()
                if not (is_event_admin(role_lower) or any(sub in role_lower for sub in extra_substrings)):
                    if request.path.startswith("/api/"):
                        return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
                    return _redirect_home(role_lower)
                blocked = _same_event_or_forbidden(session["user"], role_lower)
                if blocked is not None:
                    return blocked
                return handler(*args, **kwargs)

            wrapper.__doc__ = (handler.__doc__ or "") + f"\n\nYetki: {description}"
            return wrapper

        return gate

    # Kurulum ve etkinlik yönetimi: yalnız admin ve etkinlik yöneticisi.
    # (Eskiden hakem/müfettiş/saha ve pit yöneticisi hesapları da geçiyordu.)
    require_event_manager = _make_role_gate((), "admin, etkinlik yöneticisi")

    # Etkinlik günü çizelge işleri (maç çizelgesi, antrenman maçları, ittifaklar).
    require_field_manager = _make_role_gate(("saha_yoneticisi",), "admin, etkinlik yöneticisi, saha yöneticisi")

    # Maç Kontrol ve ekranlar: Skor Tutucu ve saha yöneticisi.
    require_match_operator = _make_role_gate(
        ("saha_yoneticisi", "skor_tutucu"),
        "admin, etkinlik yöneticisi, saha yöneticisi, skor tutucu",
    )

    # Seyirci ekranları: Maç Kontrol hesapları ve töreni yürüten seremoni hesapları
    # (tören sırasında ekranları tören görünümüne alırlar).
    require_screen_operator = _make_role_gate(
        ("saha_yoneticisi", "skor_tutucu", "seremoni"),
        "admin, etkinlik yöneticisi, saha yöneticisi, skor tutucu, seremoni",
    )

    def home_for_role(role: str | None) -> str:
        """
        Bir rolün varsayılan iniş sayfası yolunu döndürür.

        Yetkisiz bir sayfaya erişmeye çalışan kullanıcı, login yerine kendi
        ana sayfasına yönlendirilir. app_web.py index rol-yönlendirmesiyle hizalı.
        """
        role_lower = (role or "").lower()
        if role_lower == "admin" or "etkinlik_yoneticisi" in role_lower or "saha_yoneticisi" in role_lower:
            return "/setup"
        if "skor_tutucu" in role_lower:
            return "/match-control"
        if "pit_yoneticisi" in role_lower:
            return "/pit-admin"
        if "bas_mufettis" in role_lower:
            return "/head-inspector"
        if "mufettis" in role_lower or "inspector" in role_lower:
            return "/inspection-checklist" if _event_has_checklist() else "/inspection-progress"
        if "juri_danismani" in role_lower or "juri_danışmanı" in role_lower:
            return "/judge-advisor"
        if "juri" in role_lower or "jüri" in role_lower:
            return "/judging-progress"
        if "bas_hakem" in role_lower:
            return "/head-referee"
        if "hakem" in role_lower:
            return "/dashboard"  # Kırmızı ya da Mavi ittifak panelini hakem seçer
        if "seremoni" in role_lower:
            return "/award-assignment"
        return "/setup"

    def _redirect_home(role: str):
        """
        Yetkisiz sayfadan rolün ana sayfasına yönlendirir. Rol elle "jüri" ya da "inspector"
        gibi yazıldıysa ana sayfası da onu geri çevirir; sayfa kendine yönlenmesin diye
        dashboard açılır.
        """
        home = home_for_role(role)
        return redirect(url_for("dashboard") if home == request.path else home)

    def _event_has_checklist() -> bool:
        """Aktif etkinliğin oyunu dijital teftiş listesi kullanıyor mu?"""
        try:
            from src.core.games import get_game_for_event
            game = get_game_for_event(datastore, datastore.get_active_event_id())
            return bool(game.inspection_checklist())
        except Exception:
            return False

    def require_roles(*allowed_substrings):
        """
        Decorator factory: Belirli rollere (alt-string eşleşmesiyle) erişim verir.

        Admin ve etkinlik yöneticisi her zaman geçer. allowed_substrings içindeki
        herhangi biri kullanıcının rolünde geçiyorsa erişim verilir (aynı-etkinlik
        kontrolüyle). Aksi halde API → 403 JSON, sayfa → rolün ana sayfasına redirect.

        Kullanım:
            @app.get("/head-inspector")
            @require_login
            @require_roles("bas_mufettis")
            def head_inspector_page(): ...
        """
        def decorator(handler):
            @wraps(handler)
            def wrapper(*args, **kwargs):
                role = signed_in_role()
                if not role:
                    return _login_required_response()
                role_lower = role.lower()

                # Yalnız admin ve etkinlik yöneticisi her şeye erişir. Saha ve pit
                # yöneticisi yalnız kendilerine açıkça verilen sayfalara girer.
                privileged = is_event_admin(role_lower)
                allowed = privileged or any(sub in role_lower for sub in allowed_substrings)

                if not allowed:
                    if request.path.startswith("/api/"):
                        return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
                    return _redirect_home(role)

                # Aynı-etkinlik kontrolü (admin hariç)
                blocked = _same_event_or_forbidden(session["user"], role_lower)
                if blocked is not None:
                    return blocked

                return handler(*args, **kwargs)

            return wrapper

        return decorator

    return {
        "require_login": require_login,
        "require_admin": require_admin,
        "require_event_manager": require_event_manager,
        "require_field_manager": require_field_manager,
        "require_match_operator": require_match_operator,
        "require_screen_operator": require_screen_operator,
        "require_roles": require_roles,
        "home_for_role": home_for_role,
        "signed_in_role": signed_in_role,
        "is_event_admin": is_event_admin,
    }
