"""
MEMSKOR - Flask Web Uygulaması

Bu modül Flask web uygulamasının ana giriş noktasıdır. Tüm HTTP route'ları,
API endpoint'leri ve kimlik doğrulama mantığı burada tanımlanır.

Modül Yapısı:
- create_app(): Flask uygulamasını oluşturur ve yapılandırır
- require_login: Decorator - Korumalı route'lar için kimlik doğrulama
- require_admin: Decorator - Sadece admin kullanıcıları için
- require_event_manager: Decorator - Admin ve etkinlik_yoneticisi için
- Route handlers: HTTP isteklerini işleyen fonksiyonlar

Rol Bazlı Erişim Kontrolü:
- Admin: Tüm yetkiler, tüm etkinliklere erişim
- Etkinlik Yöneticisi: Sadece kendi etkinliği, tüm bölümleri görebilir
- Hakem: Setup sayfasına erişebilir, sadece Skorlama bölümünü görebilir
- Mufettis: Setup sayfasına erişebilir, sadece İnceleme bölümlerini görebilir
        - Seremoni: Setup sayfasına erişebilir, sadece Ödüller bölümünü görebilir

Bağımlılıklar:
- Flask: Web framework
- src.core.storage: Veritabanı işlemleri
- src.core.config: Yapılandırma yönetimi
"""

# Gevent monkey patching - İLK SATIRDA OLMALI
# WebSocket ve async işlemler için gevent'in stdlib'i patch etmesi gerekir
from gevent import monkey
monkey.patch_all()

from pathlib import Path
import base64
import logging
import os
import secrets
import socket

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
import qrcode
from qrcode.image.svg import SvgImage
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO, emit, join_room, leave_room

from src.core.config import Config
from src.core.storage import DataStore
from src.core.constants import RateLimitConstants
from decorators import create_decorators
from routes.inspection import register_inspection_routes
from routes.inspection_checklist import (
    register_inspection_checklist_page,
    register_inspection_checklist_routes,
)
from routes.pit import register_pit_routes
from routes.practice_matches import register_practice_matches_routes
from routes.match_schedule import register_match_schedule_routes
from routes.wifi import register_wifi_routes
from routes.archive import register_archive_routes
from routes.match_control import register_match_control_routes
from routes.screens import register_screen_routes
from routes.referee_panel import register_referee_panel_routes
from routes.head_inspector import register_head_inspector_routes
from routes.judging import register_judging_routes


def _deep_merge(base: dict, updates: dict) -> dict:
    """
    İç içe sözlükleri birleştirir; updates değerleri base üzerine yazılır.
    """
    merged = dict(base) if isinstance(base, dict) else {}
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _load_secret_key(base_path: Path) -> str:
    """
    Flask session güvenliği için secret key yükler veya oluşturur.
    
    Secret key dosyası yoksa otomatik olarak oluşturulur ve kaydedilir.
    Bu sayede her sunucu yeniden başlatıldığında aynı key kullanılır.
    
    Args:
        base_path: Proje kök dizini
        
    Returns:
        str: Secret key değeri
    """
    secret_path = base_path / "src" / "resources" / "secret.key"
    if secret_path.exists():
        return secret_path.read_text(encoding="utf-8").strip()
    secret = secrets.token_urlsafe(32)
    secret_path.write_text(secret, encoding="utf-8")
    return secret


def _get_lan_base_url(req: request) -> str:
    """
    İstek yapılan bilgisayarın LAN IP adresini ve portunu alır.
    
    QR kod oluşturma için kullanılır. Bu sayede aynı ağdaki diğer cihazlar
    (tablet, telefon vb.) QR kod ile giriş yapabilir.
    
    Args:
        req: Flask request nesnesi
        
    Returns:
        str: LAN IP adresi ve port ile birlikte base URL
             Örnek: "http://192.168.1.100:5000"
    """
    host = req.host
    port = None
    if ":" in host:
        _, port = host.rsplit(":", 1)
    ip = _get_local_ip()
    if port:
        return f"http://{ip}:{port}"
    return f"http://{ip}"


def _get_local_ip() -> str:
    """
    Bilgisayarın yerel ağ (LAN) IP adresini bulur.
    
    Google DNS'ye bağlanarak aktif ağ arayüzünün IP'sini tespit eder.
    Hata durumunda localhost döner.
    
    Returns:
        str: LAN IP adresi (örn: "192.168.1.100") veya "127.0.0.1"
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
        sock.close()
        return ip
    except OSError:
        return "127.0.0.1"


def _restore_live_matches(datastore) -> None:
    """
    Sunucu maç sırasında yeniden başladıysa oynanan maçın puanlarını ve onaylarını geri yükler.

    Canlı kayıt bellektedir. Geri yüklenmezse ekranlar 0 gösterir ve maç bu hâlde tamamlanırsa
    veritabanındaki puanların üzerine sıfır yazılır.
    """
    from src.core.scoring.realtime import get_realtime_manager
    try:
        event_id = datastore.get_active_event_id()
        if not event_id:
            return
        manager = get_realtime_manager()
        for source, list_matches in (("schedule", datastore.get_match_schedule),
                                     ("practice", datastore.get_practice_matches)):
            for match in list_matches(event_id=event_id, status="in_progress"):
                if manager.restore_match(f"{event_id}_{source}_{match['id']}", match.get("scoring_data")):
                    logging.getLogger(__name__).info("Oynanan maçın puanları geri yüklendi: %s %s", source, match["id"])
    except Exception:
        # Geri yükleme başarısız olsa da sunucu açılmalı
        logging.getLogger(__name__).exception("Oynanan maçın puanları geri yüklenemedi")


def create_app() -> Flask:
    """
    Flask uygulamasını oluşturur ve yapılandırır.
    
    Bu fonksiyon:
    1. Flask uygulamasını başlatır
    2. Template ve static klasörlerini yapılandırır
    3. Secret key'i yükler
    4. DataStore'u başlatır ve veri migrasyonu yapar
    5. Tüm route'ları tanımlar
    
    Returns:
        Flask: Yapılandırılmış Flask uygulaması
        
    Not:
        Bu fonksiyon modüler test için kullanılabilir.
        Direkt çalıştırıldığında __main__ bloğu devreye girer.
    """
    base_path = Path(__file__).resolve().parent
    config = Config(base_path=base_path)
    
    # Ortam tespiti (development/production)
    # FLASK_ENV environment variable ile kontrol edilir
    # Varsayılan: development (güvenlik için)
    flask_env = os.environ.get("FLASK_ENV", "development").lower()
    is_production = flask_env == "production"
    is_development = not is_production
    
    # Logging yapılandırması
    (base_path / 'logs').mkdir(exist_ok=True)
    
    # Production modunda logging seviyesini optimize et
    log_level = logging.WARNING if is_production else logging.INFO
    
    # Geliştirme modunda Werkzeug uyarılarını filtrele
    class DevelopmentServerFilter(logging.Filter):
        """Geliştirme sunucu uyarılarını filtreler"""
        def filter(self, record):
            # Werkzeug'un development server uyarısını filtrele
            if "WARNING: This is a development server" in record.getMessage():
                return False
            return True
    
    # Logging handler'ları oluştur
    handlers = [
        logging.FileHandler(base_path / 'logs' / 'app.log', encoding='utf-8')
    ]
    
    # Console handler - geliştirme modunda uyarıları filtrele
    console_handler = logging.StreamHandler()
    if is_development:
        console_handler.addFilter(DevelopmentServerFilter())
    handlers.append(console_handler)
    
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=handlers
    )
    
    # Production modunda bazı logger'ları daha yüksek seviyeye ayarla
    if is_production:
        # SSE ve realtime logger'larını WARNING seviyesine ayarla
        logging.getLogger('routes.match_control').setLevel(logging.WARNING)
        logging.getLogger('src.core.match_state').setLevel(logging.WARNING)
        logging.getLogger('src.core.scoring.realtime').setLevel(logging.WARNING)
    
    # Werkzeug logger'ını da filtrele (geliştirme modunda)
    if is_development:
        werkzeug_logger = logging.getLogger('werkzeug')
        werkzeug_logger.addFilter(DevelopmentServerFilter())
    
    logger = logging.getLogger(__name__)
    logger.info(f"MEMSKOR uygulaması başlatılıyor... (Ortam: {flask_env})")
    
    app = Flask(
        __name__,
        template_folder=str(base_path / "templates"),
        static_folder=str(base_path / "static"),
    )
    
    # Ortam bazlı yapılandırma
    app.config["ENV"] = flask_env
    app.config["DEBUG"] = is_development
    
    # Geliştirme modunda template'lerin otomatik yeniden yüklenmesi
    if is_development:
        app.config["TEMPLATES_AUTO_RELOAD"] = True
        app.jinja_env.auto_reload = True
    else:
        # Production'da performans için kapat
        app.config["TEMPLATES_AUTO_RELOAD"] = False
        app.jinja_env.auto_reload = False
    app.secret_key = _load_secret_key(base_path)
    datastore = DataStore(base_path=base_path)
    datastore.migrate_from_config(config.data)

    # Canlı skor hesabı maçın etkinliğindeki oyunu kullanır (events.data["game"]).
    from src.core.games import get_game_for_event
    from src.core.scoring.realtime import get_realtime_manager
    get_realtime_manager().set_game_resolver(lambda ev_id: get_game_for_event(datastore, ev_id))
    from src.core.match_state import get_match_state_manager
    get_match_state_manager(datastore).set_timings_resolver(
        lambda ev_id: get_game_for_event(datastore, ev_id).state_durations())
    _restore_live_matches(datastore)
    
    # Flask-SocketIO'yu başlat
    # CORS ayarları: Tüm origin'lere izin ver (aynı ağdaki cihazlar için)
    # gevent async_mode ile gerçek WebSocket desteği (gevent yüklü olmalı: pip install gevent)
    # NOT: gevent ile Werkzeug development server sorunsuz çalışır
    socketio = SocketIO(
        app,
        cors_allowed_origins="*",
        async_mode="gevent",  # Gevent modu - gerçek WebSocket desteği
        logger=is_development,  # Geliştirme modunda log açık
        engineio_logger=is_development,
        ping_timeout=60,  # 60 saniye ping timeout
        ping_interval=25,  # 25 saniyede bir ping gönder
    )
    
    # SocketIO instance'ını app'e ekle (route modüllerinde kullanmak için)
    app.socketio = socketio
    # DataStore'u app'e ekle (otomatik yedekleme zamanlayıcısı __main__'de erişir)
    app.datastore = datastore

    # Rate limiting yapılandırması - constants modülünden al
    limiter = Limiter(
        app=app,
        key_func=get_remote_address,
        default_limits=[
            RateLimitConstants.DEFAULT_DAILY_LIMIT,
            RateLimitConstants.DEFAULT_HOURLY_LIMIT
        ],
        storage_uri="memory://",  # Production'da Redis kullanılabilir
        strategy="fixed-window"
    )

    @app.context_processor
    def inject_active_game():
        """
        Şablonlara aktif turnuvanın oyununu verir:
        - active_game: kimlik, ad, sezon, süreler, SP sütunları
        - game_schema: puan formu şeması (None ise oyunun elle yazılmış formu kullanılır)
        - game_breakdown_labels: puan dökümü satır adları
        """
        from src.core.games import LEGACY_GAME_ID, get_game, get_game_for_event
        try:
            game = get_game_for_event(datastore)
        except Exception:
            game = get_game(LEGACY_GAME_ID)
        return {
            "active_game": game.client_info(),
            "game_schema": game.scoring_schema(),
            "game_breakdown_labels": game.breakdown_labels(),
            # Oyunun dijital teftiş kontrol listesi var mı (müfettiş sayfalarındaki bağlantı için)
            "inspection_checklist_available": bool(game.inspection_checklist()),
        }

    # Decorator'ları oluştur
    decorators = create_decorators(datastore)
    require_login = decorators["require_login"]
    require_admin = decorators["require_admin"]
    require_event_manager = decorators["require_event_manager"]
    require_field_manager = decorators["require_field_manager"]
    require_match_operator = decorators["require_match_operator"]
    require_screen_operator = decorators["require_screen_operator"]
    require_roles = decorators["require_roles"]
    home_for_role = decorators["home_for_role"]
    signed_in_role = decorators["signed_in_role"]
    is_event_admin = decorators["is_event_admin"]


    # ============================================================================
    # PUANLAMA SABİTLERİ (Tek kaynak: backend → frontend)
    # ============================================================================

    @app.get("/js/scoring_constants.js")
    def scoring_constants_js():
        """
        Aktif etkinliğin oyununa ait puanlama sabitlerini JavaScript olarak servis eder.

        window.SCORING_CONSTANTS: oyunun puan sabitleri (İstanbul ve Su için eski
        düz anahtarlar, değişmeden). window.GAME_INFO: oyun kimliği, adı, sezonu
        ve maç süreleri. Puan değerleri yalnızca oyun paketinde tanımlıdır
        (src/core/games/, İstanbul ve Su için src/core/scoring/config.py).

        Bu dosya, puanlama JS'lerinden ÖNCE <script src> ile senkron yüklenmelidir.
        """
        from src.core.games import get_game_for_event
        import json as _json

        game = get_game_for_event(datastore)
        info = game.client_info()
        body = (
            "/* OTOMATİK ÜRETİLDİ — düzenlemeyin.\n"
            "   Kaynak: src/core/games/ (aktif etkinliğin oyunu: " + game.id + ").\n"
            "   Puan değerlerini değiştirmek için oyun paketini düzenleyin. */\n"
            "window.GAME_INFO = " + _json.dumps(info, ensure_ascii=False, indent=2) + ";\n"
            "window.SCORING_CONSTANTS = " + _json.dumps(game.frontend_constants(), ensure_ascii=False, indent=2) + ";\n"
            "if (typeof applyGameTimings === \"function\") { applyGameTimings(window.GAME_INFO); }\n"
        )
        resp = Response(body, mimetype="application/javascript")
        # Puanlar veya aktif etkinlik değişince eski değer önbellekten gelmesin.
        resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.get("/api/games")
    @require_login
    def list_games_api():
        """Yazılımın bildiği oyunlar (sezonlar), en yeni önce."""
        from src.core.games import list_games
        return jsonify(list_games())

    @app.post("/api/game/calculate")
    @require_login
    def game_calculate_api():
        """
        Verilen puan verisinin skorunu, dökümünü ve SP'sini hesaplar; hiçbir şey kaydetmez.

        Maç Kontrol ve Skor Düzenle ekranları dökümü buradan alır; böylece puan
        kuralları yalnızca oyun paketinde durur.

        Body: {scoring_data: {red, blue, team_statuses}, match_type, red_alliance, blue_alliance}
        """
        from src.core.games import get_game_for_event
        body = request.get_json(silent=True) or {}
        game = get_game_for_event(datastore)
        raw = body.get("scoring_data") if isinstance(body.get("scoring_data"), dict) else {}
        sd = {
            side: game.sanitize(dict(raw.get(side))) if isinstance(raw.get(side), dict) else {}
            for side in ("red", "blue")
        }
        if isinstance(raw.get("team_statuses"), dict):
            sd["team_statuses"] = raw["team_statuses"]
        calc = game.calculate_match(sd)
        red_total = calc["red"].get("total_score", 0)
        blue_total = calc["blue"].get("total_score", 0)
        match_type = str(body.get("match_type") or "qualification")
        ranking_points = game.calculate_ranking_points(
            match_type, red_total, blue_total, sd,
            body.get("red_alliance") or [], body.get("blue_alliance") or [],
        )
        return jsonify({
            "game": game.id,
            "calculated_scores": calc,
            "ranking_points": ranking_points,
            "winner": game.playoff_winner(red_total, blue_total, sd),
        })

    @app.get("/api/game/schema")
    def game_schema_api():
        """
        Aktif etkinliğin (ya da ?event_id= ile verilen etkinliğin) oyun tanımı:
        kimlik, süreler, SP sütunları, eşitlik bozma sırası ve puan formu şeması.
        Seyirci ekranı da sürelere ihtiyaç duyduğu için giriş gerektirmez.
        """
        from src.core.games import get_game_for_event
        event_id = request.args.get("event_id", type=int)
        game = get_game_for_event(datastore, event_id)
        return jsonify(game.public_schema())

    # ============================================================================
    # SAYFA ROUTE'LARI (HTML Sayfaları)
    # ============================================================================

    @app.get("/")
    @require_login
    def index():
        """
        Ana sayfa.
        
        Kullanıcının rolüne göre yönlendirme yapar:
        - Admin: oyun ve turnuva seçimine
        - Skor Tutucu: Maç Kontrol; Robot Müfettişi: teftiş kontrol listesi
        - Diğerleri: dashboard sayfasına (okuma/erişim rolüne göre sınırlandırılır)
        """
        role_lower = (signed_in_role() or "").lower()
        # Admin girişten sonra oyunu ve turnuvayı seçer. Etkinlik yöneticisi ve diğer
        # roller kendi etkinliklerine bağlıdır; oyunu aktif turnuvadan alırlar.
        if role_lower == "admin":
            return redirect(url_for("select_event_page"))

        # Tek ekranla çalışan roller doğrudan kendi ekranına gider
        if "skor_tutucu" in role_lower or ("mufettis" in role_lower and "bas_mufettis" not in role_lower):
            return redirect(home_for_role(role_lower))

        # Diğer kullanıcılar dashboard sayfasında rol bazlı içerik görecek
        return redirect(url_for("dashboard"))

    @app.get("/select-event")
    @require_login
    def select_event_page():
        """
        Oyun (sezon) ve turnuva seçimi. Yalnızca admin: turnuvalar arasında geçer
        ya da seçtiği oyunla yeni turnuva açar. Diğer roller dashboard'a döner.
        """
        role = datastore.get_user_role(session.get("user")) or ""
        if role.lower() != "admin":
            return redirect(url_for("dashboard"))
        return render_template("select_event.html")

    @app.get("/dashboard")
    @require_login
    def dashboard():
        """
        Etkinlik yönetim dashboard'u.

        Kurulum adımlarına bağlantılar ve etkinlik özet bilgileri içerir.
        """
        return render_template("dashboard.html")

    @app.get("/inspection-tracking")
    @require_login
    @require_roles("mufettis", "bas_mufettis")
    def inspection_tracking():
        """
        İnceleme takip paneli.

        Takımların inceleme durumlarını gösteren dashboard.
        Bar chart ve liste görünümü içerir.
        """
        return render_template("inspection_tracking.html")

    @app.get("/inspection-progress")
    @require_login
    @require_roles("mufettis", "bas_mufettis")
    def inspection_progress():
        """
        İnceleme durum girişi sayfası.

        Takımların inceleme sonuçlarını (geçti/geçmedi) ve notlarını girme ekranı.
        Oyunun dijital teftiş listesi varsa (Geri Dönüştür) sonuç orada girilir; maç
        kapısı ve seyirci ekranı da oradan okur. Bu yüzden eski Geçti/Kaldı ekranı
        yerine dijital listeye yönlendirilir.
        """
        try:
            from routes.inspection_checklist import get_definition
            if get_definition(datastore):
                return redirect("/inspection-checklist")
        except Exception as e:
            logger.warning("Teftiş listesi denetlenemedi: %s", e)
        return render_template("inspection_progress.html")

    @app.get("/award-assignment")
    @require_login
    @require_roles("seremoni", "juri_danismani")
    def award_assignment():
        """
        Ödül atama sayfası.

        Jüri üyeleri için ödül-takım eşleştirmesi yapma ekranı.
        """
        return render_template("award_assignment.html")

    @app.get("/setup")
    @app.get("/setup/<step>")
    @require_login
    def setup(step=None):
        """
        Etkinlik kurulum sayfası.
        
        Tüm roller erişebilir, ancak içerik rol bazlı gösterilir:
        - Admin ve etkinlik_yoneticisi: Tüm bölümleri görebilir
        - Hakem, mufettis, seremoni: Sadece kendi işleriyle ilgili bölümleri görebilir
        
        Args:
            step: Adım adı (event, teams, accounts, inspection-schedule, vb.)
                 None ise ana setup sayfası gösterilir
        """
        return render_template("setup.html")
    
    @app.get("/api/setup/step/<step>")
    @require_login
    def get_setup_step(step):
        """
        Belirli bir kurulum adımının HTML içeriğini döndürür.
        
        Args:
            step: Adım adı (event, teams, accounts, inspection-schedule, vb.)
        
        Returns:
            HTML: Adım içeriği
        """
        # Adım adını template dosya adına çevir
        step_map = {
            "event": "step_event.html",
            "teams": "step_teams.html",
            "accounts": "step_accounts.html",
            "sponsors": "step_sponsors.html",
            "judging": "step_judging.html",
            "inspection-schedule": "step_inspection_schedule.html",
            "practice-matches": "step_practice_matches.html",
            "match-schedule": "step_match_schedule.html",
            "playoff": "step_playoff.html",
            "wifi": "step_wifi.html",
            "awards": "step_awards.html",
            "archive": "step_archive.html",
        }
        
        template_name = step_map.get(step)
        if not template_name:
            return jsonify({"error": "Geçersiz adım"}), 404

        # Rol bazlı adım erişim kontrolü (sunucu-taraflı; frontend gizlemesinin
        # backend karşılığı). Admin/yönetici tüm adımlara erişir.
        role_lower = (datastore.get_user_role(session.get("user")) or "").lower()
        is_manager = role_lower == "admin" or "etkinlik_yoneticisi" in role_lower
        # İnceleme takvimi (inspection-schedule) yalnız yönetici/admin tarafından
        # Kurulum adımında oluşturulur. Müfettişler setup adımlarına erişemez;
        # işlerini İnceleme Durum Girişi / Baş Müfettiş paneli üzerinden yapar.
        if not is_manager:
            allowed_steps = set()
            if "seremoni" in role_lower:
                allowed_steps = {"awards"}
            if "saha_yoneticisi" in role_lower:
                # Etkinlik günü çizelge işleri: deneme/sıralama maçları, play-off ittifakları
                allowed_steps = {"practice-matches", "match-schedule", "playoff"}
            if step not in allowed_steps:
                return jsonify({"error": "forbidden", "message": "Bu adıma erişim yetkiniz yok"}), 403

        try:
            return render_template(f"setup/{template_name}")
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    def _login_context() -> dict:
        """Giriş ekranında gösterilen aktif turnuva ve oyunu döndürür."""
        from src.core.games import get_game
        try:
            event_id = datastore.get_active_event_id()
            if event_id is None:
                return {}
            game = get_game(datastore.get_event_game_id(event_id))
            return {
                "active_event_name": (datastore.get_event() or {}).get("name") or "",
                "active_game_name": game.name,
                "active_game_season": game.season,
            }
        except Exception as exc:
            logger.warning("Giriş ekranı etkinlik bilgisi okunamadı: %s", exc)
            return {}

    def _login_page_without_account(username: str):
        """Hesabı seçili turnuvada olmayan kullanıcıya nedenini söyleyen giriş ekranı."""
        if datastore.get_active_event_id() is None:
            error = "Seçili turnuva yok. Yönetici hesabıyla giriş yapıp turnuvayı seçin."
        else:
            error = (
                f"“{username}” hesabı bu turnuvada yok. Bu turnuvanın hesabıyla giriş yapın. "
                "Turnuva yanlış seçildiyse, yönetici doğrusunu seçtikten sonra bu sayfayı yenileyin."
            )
        return render_template("login.html", error=error, **_login_context())

    @app.get("/login")
    def login():
        """
        Giriş sayfası.
        
        Kullanıcı zaten giriş yapmışsa ana sayfaya yönlendirir. Oturumdaki hesap seçili
        turnuvada yoksa (turnuva değişti ya da hesap silindi) nedeniyle birlikte giriş
        formunu gösterir; oturum silinmez, turnuva geri alınırsa aynen sürer.
        """
        if signed_in_role():
            return redirect(url_for("index"))
        if session.get("user"):
            return _login_page_without_account(session["user"])
        return render_template("login.html", **_login_context())

    @app.post("/login")
    @limiter.limit(RateLimitConstants.LOGIN_LIMIT)  # Brute force koruması
    def login_post():
        """
        Kullanıcı giriş işlemi (form POST).
        
        Kullanıcı adı ve şifre ile kimlik doğrulama yapar.
        Başarılı olursa session'a kullanıcı adını kaydeder.
        """
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if datastore.authenticate_user(username, password):
            session["user"] = username
            return redirect(url_for("index"))
        return render_template(
            "login.html", error="Geçersiz kullanıcı adı veya şifre.", **_login_context()
        )

    @app.get("/qr/<token>")
    @limiter.limit(RateLimitConstants.LOGIN_LIMIT)  # Brute force koruması (login ile aynı)
    def login_with_qr(token: str):
        """
        QR kod ile giriş.

        Kullanıcılar QR kod okutarak giriş yapabilir.
        Token geçerliyse oturum açılır.
        
        Args:
            token: Kullanıcının login token'ı (QR kod içinde)
        """
        username = datastore.authenticate_token(token)
        if not username:
            return redirect(url_for("login"))
        if not datastore.get_user_role(username):
            # Kart başka bir turnuvanın hesabına ait: açık oturuma dokunmadan nedenini göster
            return _login_page_without_account(username)
        session["user"] = username
        return redirect(url_for("index"))

    @app.get("/logout")
    def logout():
        """Çıkış yap - Session'ı temizle ve login sayfasına yönlendir."""
        session.clear()
        return redirect(url_for("login"))

    # ============================================================================
    # API ROUTE'LARI (JSON Endpoint'leri)
    # ============================================================================
    
    # --- ETKİNLİK YÖNETİMİ ---
    
    @app.get("/api/events")
    @require_login
    def get_events():
        """
        Tüm etkinlikleri listeler.
        
        Returns:
            JSON: Etkinlik listesi
            [{"id": 1, "name": "Etkinlik Adı", "active": true}, ...]
        """
        return jsonify(datastore.get_events())

    @app.get("/api/user/role")
    @require_login
    def get_user_role():
        """
        Mevcut kullanıcının rolünü ve bilgilerini getirir.
        
        Returns:
            JSON: {"username": "admin", "role": "admin", "event_id": 1} veya {"role": null}
        """
        username = session.get("user")
        if not username:
            return jsonify({"username": None, "role": None}), 401
        
        role = datastore.get_user_role(username)
        event_id = datastore.get_user_event_id(username)
        return jsonify({"username": username, "role": role, "event_id": event_id})
    
    @app.post("/api/events")
    @limiter.limit(RateLimitConstants.EVENT_CREATE_LIMIT)
    @require_login
    @require_event_manager
    def create_event():
        """
        Yeni etkinlik oluşturur.
        
        Request Body:
            {"name": "Etkinlik Adı"}
            
        Returns:
            JSON: {"id": event_id}
            
        Not: Oluşturulan etkinlik otomatik olarak aktif yapılır.
        """
        from src.core.games import get_game, is_known_game, CURRENT_GAME_ID
        data = request.get_json(force=True) or {}
        name = str(data.get("name", "")).strip() or "Yeni Etkinlik"
        game_id = str(data.get("game") or "").strip() or CURRENT_GAME_ID
        if not is_known_game(game_id):
            return jsonify({"error": f"Bilinmeyen oyun: {game_id}"}), 400
        game = get_game(game_id)
        event_id = datastore.create_event(name, {"game": game.id, "season": game.season})
        datastore.set_active_event(event_id)
        return jsonify({"id": event_id, "game": game.id, "game_name": game.name, "season": game.season})

    @app.post("/api/events/active")
    @require_login
    @require_event_manager
    def set_active_event():
        """
        Aktif etkinliği değiştirir.
        
        Request Body:
            {"id": event_id}
            
        Returns:
            JSON: {"ok": true}
        """
        data = request.get_json(force=True) or {}
        event_id = data.get("id")
        if not isinstance(event_id, int):
            return jsonify({"error": "invalid id"}), 400
        datastore.set_active_event(event_id)
        return jsonify({"ok": True})

    @app.delete("/api/events/<int:event_id>")
    @require_login
    @require_event_manager
    def delete_event(event_id: int):
        """
        Etkinlik siler.
        
        Args:
            event_id: Silinecek etkinliğin ID'si
            
        Returns:
            JSON: {"ok": true} veya {"error": "mesaj"}
            
        Not: Etkinlik silinince tüm takımları da silinir (CASCADE).
        """
        try:
            datastore.delete_event(event_id)
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.delete("/api/events")
    @require_login
    @require_admin
    def delete_all_events():
        """
        Tüm etkinlikleri siler (test/başlangıç için).
        
        Returns:
            JSON: {"ok": true, "deleted_count": sayı} veya {"error": "mesaj"}
            
        Not: 
            - Sadece admin kullanıcılar bu işlemi yapabilir
            - Tüm etkinlikler ve takımları silinir
        """
        try:
            events = datastore.get_events()
            count = len(events)
            for event in events:
                datastore.delete_event(event["id"])
            return jsonify({"ok": True, "deleted_count": count})
        except Exception as e:
            logger.error(f"Tüm etkinlikleri silme hatası: {str(e)}", exc_info=True)
            return jsonify({"error": str(e)}), 500

    @app.get("/api/event")
    @limiter.limit(RateLimitConstants.EVENT_READ_LIMIT)
    @require_login
    def get_event():
        """
        Aktif etkinliğin bilgilerini getirir.
        
        Returns:
            JSON: Etkinlik verisi (tüm alanlar dahil)
            
        Not:
            - Aktif etkinlik yoksa varsayılan değerler döner
            - Veri bozuksa varsayılan değerler döner
        """
        try:
            return jsonify(datastore.get_event())
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/event")
    @require_login
    @require_event_manager
    def save_event():
        """
        Aktif etkinliğin bilgilerini kaydeder.
        
        Request Body:
            {
                "name": "Etkinlik Adı",
                "code": "KOD",
                "dates": {"start": "2026-01-01", "end": "2026-01-02"},
                ...
            }
            
        Validasyonlar:
            - Etkinlik kodu max 4 karakter
            - Bitiş tarihi >= başlangıç tarihi
            - E-posta formatı kontrolü
            
        Returns:
            JSON: {"ok": true} veya {"error": "mesaj"}
        """
        data = request.get_json(force=True) or {}
        if not isinstance(data, dict):
            return jsonify({"error": "invalid payload"}), 400
        
        # Aktif etkinlik yoksa, bilinçli olarak yeni etkinlik oluşturulmalı
        if datastore.get_active_event_id() is None:
            return jsonify({"error": "Aktif etkinlik bulunamadı. Önce Yeni ile etkinlik oluşturun."}), 400
        
        # Validations
        event_code = str(data.get("code", "")).strip()
        if event_code and len(event_code) > 4:
            return jsonify({"error": "Etkinlik kodu en fazla 4 karakter olabilir"}), 400
        
        dates = data.get("dates", {})
        start_date = dates.get("start")
        end_date = dates.get("end")
        if start_date and end_date:
            from datetime import datetime
            try:
                start = datetime.fromisoformat(start_date.replace("Z", "+00:00"))
                end = datetime.fromisoformat(end_date.replace("Z", "+00:00"))
                if end < start:
                    return jsonify({"error": "Bitiş tarihi başlangıç tarihinden önce olamaz"}), 400
            except (ValueError, AttributeError):
                pass  # Invalid date format, let it pass
        
        email = data.get("organizer", {}).get("email", "").strip()
        if email:
            import re
            if not re.match(r"^[^\s@]+@[^\s@]+\.[^\s@]+$", email):
                return jsonify({"error": "Geçerli bir e-posta adresi giriniz"}), 400
        
        try:
            # Boş ad/kod ile mevcut değerleri EZME: form kısmen boş gönderilirse (ör. match-control
            # gibi tam etkinlik formu olmayan bir sayfadan kaydet) etkinlik adı kazara silinmesin.
            if not str(data.get("name", "")).strip():
                data.pop("name", None)
            if not str(data.get("code", "")).strip():
                data.pop("code", None)
            existing = datastore.get_event()
            # Oyun turnuva açılırken seçilir. Puan girildikten sonra değiştirilemez;
            # aksi halde kayıtlı maçlar başka oyunun kurallarıyla okunur.
            from src.core.games import get_game, is_known_game
            requested_game = data.pop("game", None)
            # Kura sonuçları yalnızca kura ucundan yazılır
            data.pop("ranking_lottery", None)
            data.pop("ranking_lottery_log", None)
            # Teftiş kapısı kararları yalnızca kendi ucundan yazılır
            data.pop("inspection_overrides", None)
            active_id = datastore.get_active_event_id()
            current_game = datastore.get_event_game_id(active_id)
            if requested_game and requested_game != current_game:
                if not is_known_game(requested_game):
                    return jsonify({"error": f"Bilinmeyen oyun: {requested_game}"}), 400
                if datastore.event_has_scores(active_id):
                    return jsonify({"error": "Bu turnuvada maç oynanmış; oyun değiştirilemez."}), 400
                data["game"] = requested_game
                data["season"] = get_game(requested_game).season
                get_realtime_manager().clear_game_cache()
            merged = _deep_merge(existing, data)
            # Sezon her zaman oyundan gelir (formdaki alan yalnızca gösterim içindir)
            merged["season"] = get_game(merged.get("game") or current_game).season
            datastore.save_event(merged)
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/admin/backup")
    @require_login
    @require_admin
    def manual_backup():
        """
        Operatörün talep üzerine anlık veritabanı yedeği almasını sağlar
        (örn. riskli bir işlemden önce). Otomatik yedek zaten arka planda çalışır.
        """
        try:
            from src.core.backup_scheduler import run_backup, _auto_backup_dir
            path = run_backup(datastore, keep=int(os.environ.get("MEMSKOR_BACKUP_KEEP", "48")))
            if not path:
                return jsonify({"ok": False, "error": "Yedek alınamadı"}), 500
            backup_dir = _auto_backup_dir(datastore)
            count = len(list(backup_dir.glob("data_*.db")))
            return jsonify({"ok": True, "file": path.name, "total_auto_backups": count})
        except Exception as e:
            return jsonify({"ok": False, "error": str(e)}), 500

    @app.get("/api/awards")
    @require_login
    def get_awards():
        """
        Aktif etkinliğin ödül listesini döndürür.

        Returns:
            JSON: Ödül listesi
        """
        event_data = datastore.get_event()
        awards = event_data.get("awards", [])
        if not isinstance(awards, list):
            awards = []
        return jsonify(awards)

    @app.get("/api/awards/templates")
    @require_login
    def get_award_templates():
        """
        Aktif etkinliğin oyununa ait ödül şablonu ve ödül kuralları.

        Returns:
            JSON: {game, title, templates: [...], rules: {...}}
        """
        from src.core.games import get_game_for_event
        game = get_game_for_event(datastore, datastore.get_active_event_id())
        return jsonify({
            "game": {"id": game.id, "name": game.name, "season": game.season},
            "title": game.award_template_title or f"{game.name} ödül şablonu",
            "templates": game.award_templates(),
            "rules": dict(game.award_rules),
        })

    @app.get("/api/awards/suggestions")
    @require_login
    @require_roles("juri", "seremoni")
    def get_award_suggestions():
        """
        Saha verisinden çıkan ödül adayları (ör. Otonom Mod için ortalama OKS puanı)
        ve ödül atama kuralları. Öneridir; atamayı değiştirmez.

        Returns:
            JSON: {game, rules, suggestions: {ödül adı: {basis, note, candidates}}, completed_count}
        """
        from src.core.games import get_game_for_event, rank_event_teams
        event_id = datastore.get_active_event_id()
        game = get_game_for_event(datastore, event_id)
        payload = {"game": game.id, "rules": dict(game.award_rules), "suggestions": {}, "completed_count": 0}
        if event_id is None:
            return jsonify(payload)
        try:
            qualification_matches = [
                m for m in datastore.get_match_schedule(event_id=event_id, status="completed")
                if (m.get("match_type") or "qualification").strip() == "qualification"
            ]
            payload["completed_count"] = len(qualification_matches)
            if qualification_matches:
                ranked = rank_event_teams(datastore, event_id, qualification_matches)
                suggestions = game.award_suggestions(ranked)
                team_names = {str(t.get("number")): (t.get("name") or "") for t in (datastore.get_teams() or [])}
                for suggestion in suggestions.values():
                    for candidate in suggestion.get("candidates", []):
                        candidate["name"] = team_names.get(str(candidate.get("team")), "")
                payload["suggestions"] = suggestions
        except Exception as e:
            logger.warning("Ödül önerileri hesaplanamadı: %s", e)
            payload["error"] = str(e)
        return jsonify(payload)

    @app.get("/api/public/teams")
    def get_teams_public():
        """
        Seyirci ekranı için takım listesini döndürür (giriş gerektirmez).
        Seyirci ekranları oturum açmadan açılabilsin diye public; takım adlarını
        maç/sıralama görünümlerinde göstermek için kullanılır.
        """
        try:
            return jsonify(datastore.get_teams())
        except Exception:
            return jsonify([])

    @app.get("/api/public/awards")
    def get_awards_public():
        """
        Seyirci ekranı için ödül listesini döndürür (giriş gerektirmez).
        """
        event_data = datastore.get_event()
        awards = event_data.get("awards", [])
        if not isinstance(awards, list):
            awards = []
        return jsonify(awards)

    @app.get("/api/public/event-info")
    def get_event_info_public():
        """
        Seyirci ekranı için aktif etkinlik adı/kodu (giriş gerektirmez).
        Maç kontrol ile aynı etkinlik: get_active_event_id() tek kaynaktır.
        """
        from src.core.games import get_game
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"name": "", "code": "", "id": None})
        event_data = datastore.get_event()
        game = get_game(datastore.get_event_game_id(event_id))
        game_fields = {"game": game.id, "game_name": game.name, "season": game.season}
        if not event_data:
            return jsonify({"name": "", "code": "", "id": event_id, **game_fields})
        return jsonify({
            "id": event_id,
            "name": event_data.get("name") or "",
            "code": event_data.get("code") or "",
            **game_fields,
        })

    @app.get("/api/public/rankings")
    def get_rankings_public():
        """
        Seyirci ekranı için sıralama verisini döndürür (giriş gerektirmez).
        Tamamlanan sıralama maçlarından SP sıralamasını hesaplar.
        """
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"rankings": [], "completed_count": 0})

        completed_matches = datastore.get_match_schedule(
            event_id=event_id,
            status="completed",
        )
        qualification_matches = [
            m for m in completed_matches
            if (m.get("match_type") or "qualification").strip() == "qualification"
        ]

        if not qualification_matches:
            return jsonify({"rankings": [], "completed_count": 0})

        # Eksik SP verisi etkinliğin oyununa göre tamamlanır ve sıralama hesaplanır
        from src.core.games import get_game_for_event, rank_event_teams
        game = get_game_for_event(datastore, event_id)
        rankings = rank_event_teams(datastore, event_id, qualification_matches)
        return jsonify({
            "rankings": rankings,
            "completed_count": len(qualification_matches),
            "game": game.id,
            "sp_columns": game.sp_columns,
        })

    @app.get("/api/public/inspection-status")
    def get_inspection_status_public():
        """
        Seyirci ekranı için inceleme durumlarını döndürür (giriş gerektirmez).
        """
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"teams": [], "slots": []})
        teams = datastore.get_teams()
        slots = datastore.get_inspection_slots(event_id=event_id)
        payload = {"teams": teams, "slots": slots}
        # Oyunun dijital kontrol listesi varsa takım durumları oradan gelir
        from routes.inspection_checklist import get_definition
        from src.core import inspection_checklist as checklist
        definition = get_definition(datastore, event_id)
        if definition:
            records = datastore.list_inspection_checklists(event_id)
            public_summary = {}
            for t in teams:
                if not t.get("number"):
                    continue
                summary = checklist.summarize(records.get(str(t.get("number"))), definition)
                # Açık uçta müfettiş ve onaylayan hesap adları gösterilmez
                summary.pop("inspector", None)
                summary.pop("approved_by", None)
                public_summary[str(t.get("number"))] = summary
            payload["checklist"] = public_summary
        return jsonify(payload)

    @app.post("/api/awards")
    @require_login
    def save_awards():
        """
        Aktif etkinliğin ödül listesini kaydeder.

        Request Body:
            [
                {"name": "...", "category": "...", "type": "...", "sponsor": "...", "description": "..."},
                ...
            ]
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_edit = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
        )
        if not can_edit:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403

        data = request.get_json(force=True) or []
        if not isinstance(data, list):
            return jsonify({"error": "invalid payload"}), 400

        cleaned = []
        for item in data:
            if not isinstance(item, dict):
                continue
            cleaned.append(
                {
                    "name": str(item.get("name", "")).strip(),
                    "category": str(item.get("category", "")).strip(),
                    "type": str(item.get("type", "")).strip(),
                    "sponsor": str(item.get("sponsor", "")).strip(),
                    "description": str(item.get("description", "")).strip(),
                }
            )

        event_data = datastore.get_event()
        event_data["awards"] = cleaned
        datastore.save_event(event_data)
        return jsonify({"ok": True, "count": len(cleaned)})

    # --- ÖDÜL KAZANANLARI VE TÖREN YÖNETİMİ ---
    
    def _public_ceremony_payload(state):
        """
        Seyirci ekranına giden tören verisi: kazanan takım yalnız "showing_winner"
        adımında, jüri notu "showing_note" adımından itibaren gönderilir. Daha önce
        açıklanmış bir ödül yeniden gösterilirse bilgiler olduğu gibi gider.
        """
        if not isinstance(state, dict):
            return state
        out = dict(state)
        award = out.get("current_award")
        if isinstance(award, dict) and not award.get("announced"):
            step = out.get("current_step") or "showing_award"
            hidden = dict(award)
            if step != "showing_winner":
                hidden["winner_team_number"] = None
                hidden["winner_team_name"] = None
            if step not in ("showing_note", "showing_winner"):
                hidden["jury_note"] = None
            out["current_award"] = hidden
        return out

    @app.get("/api/award-winners")
    @require_login
    @require_roles("seremoni", "juri_danismani")
    def get_award_winners():
        """
        Aktif etkinliğin ödül kazananlarını döndürür (jüri notlarıyla).
        Yalnız ödülleri giren Jüri Danışmanı, töreni yürüten seremoni hesapları
        ve etkinlik yöneticisi görür.
        """
        try:
            winners = datastore.get_award_winners()
            return jsonify(winners)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.get("/api/public/award-winners")
    def get_award_winners_public():
        """
        Seyirci ekranı için ödül kazananlarını döndürür (giriş gerektirmez).
        Yalnız törende açıklanmış ödüller döner; açıklanmamış kazanan ve jüri
        notu tören öncesinde bu adresten okunamaz.
        """
        try:
            winners = [w for w in datastore.get_award_winners() if w.get("announced")]
            return jsonify(winners)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.post("/api/award-winners")
    @require_login
    def save_award_winners():
        """
        Ödül kazananlarını toplu olarak kaydeder.
        
        Request Body:
            [
                {
                    "award_name": "...",
                    "award_category": "...",
                    "award_description": "...",
                    "winner_team_number": "...",
                    "winner_team_name": "...",
                    "jury_note": "...",
                    "presentation_order": 0
                },
                ...
            ]
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        # Ödül kararlarını Jüri Danışmanı girer; seremoni hesapları töreni yürütür.
        # Jüri üyeleri ve saha/pit yöneticisi ödül yazamaz.
        can_edit = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "juri_danismani" in role_lower
            or "seremoni" in role_lower
        )
        if not can_edit:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        data = request.get_json(force=True) or []
        if not isinstance(data, list):
            return jsonify({"error": "invalid payload"}), 400
        
        try:
            count = datastore.bulk_save_award_winners(data)
            
            # WebSocket ile tüm audience ekranlarına awards güncellemesini bildir
            socketio.emit("awards_update", {
                "type": "awards_update",
                "count": count
            }, namespace="/audience")
            logger.info(f"Awards update broadcast: {count} kazanan güncellendi")

            # Oyunun ödül kuralları yalnız uyarı üretir; kayıt engellenmez.
            warnings = []
            try:
                from src.core.games import get_game_for_event
                from src.core.games.awards import jury_award_conflicts
                game = get_game_for_event(datastore, datastore.get_active_event_id())
                if game.award_rules.get("one_jury_award_per_team"):
                    awards = (datastore.get_event() or {}).get("awards") or []
                    exempt = game.award_rules.get("jury_limit_exempt_prefixes") or ()
                    for conflict in jury_award_conflicts(awards, datastore.get_award_winners(), exempt):
                        warnings.append({
                            "rule": "one_jury_award_per_team",
                            "team": conflict["team"],
                            "awards": conflict["awards"],
                            "message": f"{conflict['team']} numaralı takım birden fazla jüri ödülüne atanmış: "
                                       + ", ".join(conflict["awards"]),
                        })
            except Exception as e:
                logger.warning("Ödül kuralı denetlenemedi: %s", e)

            return jsonify({"ok": True, "count": count, "warnings": warnings})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.delete("/api/award-winners/<int:winner_id>")
    @require_login
    def delete_award_winner(winner_id):
        """
        Ödül kazananını siler.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_edit = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "juri_danismani" in role_lower
            or "seremoni" in role_lower
        )
        if not can_edit:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            success = datastore.delete_award_winner(winner_id)
            if success:
                return jsonify({"ok": True})
            else:
                return jsonify({"error": "Kayıt bulunamadı"}), 404
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    # --- TÖREN KONTROL API'leri ---
    
    @app.get("/api/ceremony/state")
    @require_login
    def get_ceremony_state():
        """
        Tören durumunu döndürür.
        """
        try:
            state = datastore.get_ceremony_state()
            return jsonify(state)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.get("/api/public/ceremony")
    def get_ceremony_state_public():
        """
        Seyirci ekranı için tören durumunu döndürür (giriş gerektirmez).
        Kazanan takım açıklanma adımına kadar gönderilmez.
        """
        try:
            state = datastore.get_ceremony_state()
            return jsonify(_public_ceremony_payload(state))
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.post("/api/ceremony/start")
    @require_login
    def start_ceremony():
        """
        Tören sunumunu başlatır.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_control = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
            or "mc" in role_lower
        )
        if not can_control:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            result = datastore.start_ceremony()
            if "error" in result:
                return jsonify(result), 400
            
            # SocketIO ile tüm seyirci ekranlarına bildir (/audience namespace)
            socketio.emit("ceremony_update", _public_ceremony_payload(result), namespace="/audience")
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.post("/api/ceremony/next")
    @require_login
    def next_ceremony_step():
        """
        Tören sunumunda bir sonraki adıma geçer.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_control = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
            or "mc" in role_lower
        )
        if not can_control:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            body = request.get_json(silent=True) or {}
            state = datastore.get_ceremony_state()
            if state["is_active"] and body.get("from_step") and (
                (body.get("from_award_id"), body["from_step"]) != (state["current_award_id"], state["current_step"])
            ):
                # Yanıtı kaybolduğu için yinelenen ya da ekranı geride kalmış istek: adım zaten geçildi
                result = {"success": True, **state}
            else:
                result = datastore.next_ceremony_step()
            if "error" in result:
                return jsonify(result), 400
            
            # SocketIO ile tüm seyirci ekranlarına bildir (/audience namespace)
            socketio.emit("ceremony_update", _public_ceremony_payload(result), namespace="/audience")
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.post("/api/ceremony/show/<int:award_id>")
    @require_login
    def show_ceremony_award(award_id):
        """
        Belirli bir ödülü gösterir.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_control = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
            or "mc" in role_lower
        )
        if not can_control:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            result = datastore.show_specific_award(award_id)
            if "error" in result:
                return jsonify(result), 400
            
            # SocketIO ile tüm seyirci ekranlarına bildir (/audience namespace)
            socketio.emit("ceremony_update", _public_ceremony_payload(result), namespace="/audience")
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500
    
    @app.post("/api/ceremony/stop")
    @require_login
    def stop_ceremony():
        """
        Töreni durdurur.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_control = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
            or "mc" in role_lower
        )
        if not can_control:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            result = datastore.stop_ceremony()
            
            # SocketIO ile tüm seyirci ekranlarına bildir (/audience namespace)
            socketio.emit("ceremony_update", {"is_active": False, "current_step": "idle"}, namespace="/audience")
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/ceremony/show-by-name")
    @require_login
    def show_ceremony_award_by_name():
        """
        Belirli bir ödülü ismine göre gösterir.
        """
        username = session.get("user")
        role = datastore.get_user_role(username) or ""
        role_lower = role.lower()
        can_control = (
            role_lower == "admin"
            or "etkinlik_yoneticisi" in role_lower
            or "seremoni" in role_lower
            or "mc" in role_lower
        )
        if not can_control:
            return jsonify({"error": "forbidden", "message": "Bu işlem için yetkiniz yok"}), 403
        
        try:
            data = request.get_json(force=True) or {}
            award_name = data.get("award_name", "").strip()
            if not award_name:
                return jsonify({"error": "award_name gerekli"}), 400
            
            # Ödülü ismine göre bul
            winners = datastore.get_award_winners()
            award = next((w for w in winners if w["award_name"] == award_name), None)
            if not award:
                return jsonify({"error": "Ödül bulunamadı"}), 404
            
            result = datastore.show_specific_award(award["id"])
            if "error" in result:
                return jsonify(result), 400
            
            # SocketIO ile tüm seyirci ekranlarına bildir (/audience namespace)
            socketio.emit("ceremony_update", _public_ceremony_payload(result), namespace="/audience")
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    # --- TAKIM YÖNETİMİ ---
    
    @app.get("/api/sponsors")
    @require_login
    def get_sponsors():
        """
        Aktif etkinliğin sponsor listesini döndürür.

        Returns:
            JSON: [{"name": "...", "level": "...", "website": "..."}, ...]
        """
        try:
            event_data = datastore.get_event()
            return jsonify(event_data.get("sponsors", []))
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/sponsors")
    @require_login
    @require_event_manager
    def save_sponsors():
        """
        Aktif etkinliğin sponsor listesini kaydeder (tüm listeyi değiştirir).

        Request Body: [{"name": "...", "level": "...", "website": "..."}, ...]
        """
        data = request.get_json(force=True)
        if not isinstance(data, list):
            return jsonify({"error": "Sponsor listesi bir dizi olmalı"}), 400
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"error": "Aktif etkinlik bulunamadı"}), 400
        cleaned = []
        for item in data:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "")).strip()
            if not name:
                continue
            cleaned.append({
                "name": name[:120],
                "level": str(item.get("level", "")).strip()[:60],
                "website": str(item.get("website", "")).strip()[:200],
            })
        event_data = datastore.get_event()
        event_data["sponsors"] = cleaned
        datastore.save_event(event_data)
        return jsonify({"ok": True, "count": len(cleaned)})

    @app.get("/api/teams")
    @require_login
    def get_teams():
        """
        Aktif etkinliğin takımlarını listeler.
        
        Returns:
            JSON: Takım listesi
            [{"number": "2025", "name": "Takım Adı", ...}, ...]
            
        Not:
            - Aktif etkinlik yoksa boş liste döner
        """
        try:
            return jsonify(datastore.get_teams())
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/teams")
    @require_login
    @require_event_manager
    def save_teams():
        """
        Aktif etkinliğin takımlarını kaydeder.
        
        Request Body:
            [
                {"number": "2025", "name": "Takım Adı", "school": "...", ...},
                ...
            ]
            
        Validasyonlar:
            - Aynı takım numarası birden fazla kez kullanılamaz
            
        Returns:
            JSON: {"ok": true} veya {"error": "mesaj"}
        """
        data = request.get_json(force=True) or []
        if not isinstance(data, list):
            return jsonify({"error": "invalid payload"}), 400
        
        # Validate duplicate team numbers
        team_numbers = {}
        duplicates = []
        for idx, team in enumerate(data):
            number = str(team.get("number", "")).strip()
            if number:
                if number in team_numbers:
                    duplicates.append(number)
                else:
                    team_numbers[number] = idx
        
        if duplicates:
            return jsonify({"error": f"Aynı takım numarası birden fazla kez kullanılamaz: {', '.join(set(duplicates))}"}), 400
        
        try:
            if datastore.get_active_event_id() is None:
                return jsonify({"error": "Aktif etkinlik bulunamadı. Önce etkinlik seçin."}), 400
            datastore.save_teams(data)
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/teams/seed")
    @require_login
    @require_event_manager
    def seed_teams():
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"error": "Aktif etkinlik bulunamadı. Önce etkinlik oluşturun."}), 400
        teams = config.data.get("teams")
        if not isinstance(teams, list) or not teams:
            return jsonify({"error": "no teams in config"}), 400
        datastore.save_teams_for_event(event_id, teams)
        return jsonify({"ok": True, "event_id": event_id, "count": len(teams)})

    # --- YENİ YARIŞMA İÇİN SIFIRLAMA (ADMIN) ---

    @app.post("/api/admin/reset-event")
    @require_login
    @require_admin
    def reset_event_data():
        """
        Yeni bir yarışma için veritabanını yedekler ve etkinlik verilerini sıfırlar.

        Adımlar:
            1. Mevcut veritabanı backups/ altına zaman damgalı yedeklenir.
            2. Etkinlik/takım/maç/skor/inceleme/ödül verileri ve admin dışı
               kullanıcılar silinir (şema ve admin korunur).
            3. Varsayılan admin garanti edilir.

        Sadece admin erişebilir (require_admin). Geri alınamaz; ama önce yedek alınır.
        """
        try:
            backup_path = datastore.backup_database()
            summary = datastore.reset_event_data()
            datastore.ensure_default_admin()
            logging.info("Yeni yarışma için veritabanı sıfırlandı. Yedek: %s", backup_path)
            return jsonify({
                "ok": True,
                "backup": str(backup_path),
                "deleted": summary,
            })
        except Exception as exc:  # noqa: BLE001
            logging.exception("Veritabanı sıfırlama başarısız")
            return jsonify({"error": str(exc)}), 500

    # --- KULLANICI YÖNETİMİ ---

    def _may_see_login_token(viewer_role_lower: str, user: dict) -> bool:
        """
        Bir hesabın giriş kodunu (QR kartını) isteği yapan rol görebilir mi?

        Giriş kodu şifre yerine geçer. Admin hepsini görür; etkinlik yöneticisi kendi
        turnuvasının hesaplarını görür, turnuvaya bağlı olmayan admin hesabını göremez
        (yoksa kartı okutup admin olurdu). Diğer roller hiçbirini göremez.
        """
        if viewer_role_lower == "admin":
            return True
        if not is_event_admin(viewer_role_lower):
            return False
        return (user.get("role") or "").lower() != "admin"

    @app.get("/api/users")
    @require_login
    def list_users():
        """
        Kullanıcıları listeler.
        
        Query Parameters:
            include_password=1: Şifreleri de dahil et (varsayılan: false)
                                SADECE admin kullanıcılar için geçerlidir; admin
                                değilse parametre yok sayılır (şifreler döndürülmez).

        Returns:
            JSON: Kullanıcı listesi
            [{"username": "...", "role": "...", "password": "..."}, ...]
            Admin ve etkinlik yöneticisine ayrıca "login_token" döner.
        """
        role_lower = (datastore.get_user_role(session.get("user")) or "").lower()
        # Güvenlik: Düz şifreler yalnızca admin kullanıcılara döndürülür.
        include_password = request.args.get("include_password") == "1" and role_lower == "admin"
        users = datastore.list_users(include_password=include_password)
        # Giriş kodu (login_token) şifre yerine geçer: kodu bilen /qr/<kod> ile o hesap
        # olarak girer. Yalnız hesapları yöneten rollere döner; yönetici (admin) hesabının
        # kodu etkinlik yöneticisine de verilmez.
        for user in users:
            if not _may_see_login_token(role_lower, user):
                user.pop("login_token", None)
        return jsonify(users)

    @app.post("/api/users")
    @require_login
    @require_admin
    def create_user():
        """
        Yeni kullanıcı oluşturur.
        
        Request Body:
            {
                "username": "kullanici_adi",
                "password": "sifre",
                "role": "rol"
            }
            
        Returns:
            JSON: {"ok": true, "token": "login_token"}
        """
        data = request.get_json(force=True) or {}
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", "")).strip()
        role = str(data.get("role", "admin")).strip() or "admin"
        if not username or not password:
            return jsonify({"error": "missing fields"}), 400
        token = datastore.create_user(username, password, role)
        return jsonify({"ok": True, "token": token})

    @app.post("/api/users/delete")
    @require_login
    @require_admin
    def delete_user_post():
        try:
            data = request.get_json(force=True) or {}
            username = str(data.get("username", "")).strip()
            if not username:
                return jsonify({"error": "missing username"}), 400
            if username.lower() == "admin":
                return jsonify({"error": "Admin kullanıcısı silinemez"}), 403
            datastore.delete_user(username)
            if session.get("user") == username:
                session.clear()
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.post("/api/users/delete_all")
    @require_login
    @require_admin
    def delete_all_users_post():
        try:
            # Admin kullanıcısını koru
            datastore.delete_all_users(keep_admin=True)
            # Eğer admin kullanıcısı yoksa, yeniden oluştur
            users = datastore.list_users()
            admin_exists = any(u.get("username", "").lower() == "admin" for u in users)
            if not admin_exists:
                datastore.create_user("admin", "admin123", "admin")
            # Sadece admin değilse session'ı temizle
            if session.get("user", "").lower() != "admin":
                session.clear()
            return jsonify({"ok": True})
        except Exception as e:
            return jsonify({"error": str(e)}), 500

    @app.delete("/api/users")
    @require_login
    @require_admin
    def delete_all_users():
        # Admin kullanıcısını koru (POST karşılığı ile tutarlı)
        datastore.delete_all_users(keep_admin=True)
        users = datastore.list_users()
        admin_exists = any(u.get("username", "").lower() == "admin" for u in users)
        if not admin_exists:
            datastore.create_user("admin", "admin123", "admin")
        if session.get("user", "").lower() != "admin":
            session.clear()
        return jsonify({"ok": True})

    @app.delete("/api/users/<username>")
    @require_login
    @require_admin
    def delete_user(username: str):
        if username.lower() == "admin":
            return jsonify({"error": "Admin kullanıcısı silinemez"}), 403
        datastore.delete_user(username)
        if session.get("user") == username:
            session.clear()
        return jsonify({"ok": True})

    @app.post("/api/users/defaults")
    @limiter.limit(RateLimitConstants.USER_DEFAULTS_LIMIT)
    @require_login
    @require_event_manager
    def create_default_users():
        """
        Varsayılan rol kullanıcılarını oluşturur.
        
        Etkinlik koduna göre önek eklenir (örn: "ISTA_etkinlik_yoneticisi").
        Mevcut kullanıcılar varsa şifreleri güncellenir.
        
        Returns:
            JSON: Oluşturulan kullanıcı listesi
            [{"username": "...", "password": "...", "token": "..."}, ...]
        """
        created = datastore.create_default_role_users()
        return jsonify(created)

    # ============================================================================
    # İNCELEME SLOTLARI API (Blueprint ile yönetiliyor)
    # ============================================================================
    
    # Inspection route'larını Blueprint'e kaydet
    from flask import Blueprint
    inspection_bp = Blueprint("inspection", __name__, url_prefix="/api")
    register_inspection_routes(inspection_bp, datastore, require_login, require_event_manager, socketio, require_roles=require_roles)
    app.register_blueprint(inspection_bp)

    # Teftiş kontrol listesi (oyun paketinden gelen maddeler)
    inspection_checklist_bp = Blueprint("inspection_checklist", __name__, url_prefix="/api")
    register_inspection_checklist_routes(
        inspection_checklist_bp, datastore, require_login, require_match_operator, require_roles
    )
    app.register_blueprint(inspection_checklist_bp)
    register_inspection_checklist_page(app, datastore, require_login, require_roles)

    # Pit (saha/etkinlik alanı) yönetimi route'ları (url_prefix yok: yollar tam tanımlı)
    pit_bp = Blueprint("pit", __name__)
    register_pit_routes(pit_bp, datastore, require_login, require_roles)
    app.register_blueprint(pit_bp)

    # Practice Matches route'larını Blueprint'e kaydet
    practice_matches_bp = Blueprint("practice_matches", __name__, url_prefix="/api")
    register_practice_matches_routes(practice_matches_bp, datastore, require_login, require_field_manager)
    app.register_blueprint(practice_matches_bp)

    # Match Schedule route'larını Blueprint'e kaydet
    match_schedule_bp = Blueprint("match_schedule", __name__, url_prefix="/api")
    register_match_schedule_routes(match_schedule_bp, datastore, require_login, require_field_manager)
    app.register_blueprint(match_schedule_bp)

    # WiFi Kanal Atama route'larını Blueprint'e kaydet
    wifi_bp = Blueprint("wifi", __name__, url_prefix="/api")
    register_wifi_routes(wifi_bp, datastore, require_login, require_event_manager)
    app.register_blueprint(wifi_bp)

    # Arşiv yönetimi route'larını Blueprint'e kaydet
    archive_bp = Blueprint("archive", __name__, url_prefix="/api")
    register_archive_routes(archive_bp, datastore, require_login, require_event_manager, limiter, require_admin=require_admin)
    app.register_blueprint(archive_bp)
    
    # Maç Kontrol route'larını Blueprint'e kaydet
    match_control_bp = Blueprint("match_control", __name__, url_prefix="")
    register_match_control_routes(match_control_bp, datastore, require_login, require_match_operator, socketio)
    app.register_blueprint(match_control_bp)
    
    # Hakem Paneli route'larını Blueprint'e kaydet
    referee_panel_bp = Blueprint("referee_panel", __name__, url_prefix="")
    register_referee_panel_routes(referee_panel_bp, datastore, require_login, socketio, require_roles=require_roles)
    app.register_blueprint(referee_panel_bp)

    # Baş Müfettiş Paneli route'larını Blueprint'e kaydet
    head_inspector_bp = Blueprint("head_inspector", __name__, url_prefix="")
    register_head_inspector_routes(head_inspector_bp, datastore, require_login, require_roles)
    app.register_blueprint(head_inspector_bp)

    # Jüri Görüşme route'larını Blueprint'e kaydet
    judging_bp = Blueprint("judging", __name__, url_prefix="")
    register_judging_routes(judging_bp, datastore, require_login, require_event_manager, require_roles, socketio)
    app.register_blueprint(judging_bp)
    
    # Seyirci ekranları route'larını Blueprint'e kaydet
    screens_bp = Blueprint("screens", __name__, url_prefix="")
    register_screen_routes(screens_bp, datastore, require_login, require_screen_operator, socketio)
    app.register_blueprint(screens_bp)

    # Sıralama sonuçları sayfası (blueprint'lerden sonra kayıt - 404 önlemek için)
    @app.route("/rankings", methods=["GET"])
    @require_login
    def rankings_page():
        """Sıralama maçları sonuçları sayfası. SP sıralaması ve tamamlanan maçlar listesi."""
        return render_template("rankings.html")

    @app.route("/ranking-details", methods=["GET"])
    @require_login
    def ranking_details_page():
        """SP eşitlik bozma kriterlerini detaylı gösteren sayfa."""
        return render_template("ranking_details.html")

    @app.route("/match-results-report", methods=["GET"])
    @require_login
    def match_results_report_page():
        """
        Maç sonuçları raporu sayfası.

        Tamamlanan maçların filtrelenmesi, CSV çıktısı ve yazdırma için UI sağlar.
        """
        return render_template("match_results_report.html")

    # Eski route'lar kaldırıldı - Blueprint kullanılıyor (routes/inspection.py, routes/practice_matches.py)

    @app.get("/api/users/qr")
    @require_login
    @require_event_manager
    def get_user_qr_list():
        """
        Tüm kullanıcılar için QR kod oluşturur.

        Kart, okutanı o hesap olarak içeri alır; bu yüzden liste yalnız admin ve
        etkinlik yöneticisine açıktır. Admin hesabının kartı yalnız admine döner.
        
        QR kodlar LAN IP adresi ile oluşturulur, böylece aynı ağdaki
        cihazlar QR kod ile giriş yapabilir.
        
        Returns:
            JSON: QR kod listesi
            [{"username": "...", "role": "...", "url": "...", "qr": "data:image..."}, ...]
        """
        base_url = _get_lan_base_url(request)
        role_lower = (datastore.get_user_role(session.get("user")) or "").lower()
        users = datastore.list_users()
        results = []
        for user in users:
            token = user.get("login_token")
            if not token or not _may_see_login_token(role_lower, user):
                continue
            url = f"{base_url}/qr/{token}"
            qr = qrcode.QRCode(box_size=2, border=1)
            qr.add_data(url)
            qr.make(fit=True)
            img = qr.make_image(image_factory=SvgImage)
            svg_bytes = img.to_string()
            data_url = "data:image/svg+xml;base64," + base64.b64encode(
                svg_bytes
            ).decode("ascii")
            results.append({"username": user["username"], "role": user["role"], "url": url, "qr": data_url})
        return jsonify(results)

    # SocketIO instance'ını döndür (route modüllerinde kullanmak için)
    return app, socketio

# Flask CLI ve gunicorn için module-level değişkenler.
# Uygulama ilk istendiğinde kurulur (PEP 562 modül __getattr__): `import app_web`
# tek başına veritabanına dokunmaz; testler create_app()'i geçici dizinle çağırabilir.
_APP_PAIR = None


def _get_app_pair():
    global _APP_PAIR
    if _APP_PAIR is None:
        _APP_PAIR = create_app()
    return _APP_PAIR


def __getattr__(name):
    if name in ("application", "app"):
        return _get_app_pair()[0]
    if name == "socketio_instance":
        return _get_app_pair()[1]
    raise AttributeError(f"module 'app_web' has no attribute {name!r}")

if __name__ == "__main__":
    """
    Flask uygulamasını çalıştırır.
    
    Ortam Kontrolü:
        - FLASK_ENV=development (varsayılan): Geliştirme modu, debug açık
        - FLASK_ENV=production: Üretim modu, debug kapalı
        
    Not: WebSocket desteği için Flask-SocketIO kullanılıyor.
    Üretim ortamında eventlet veya gunicorn ile eventlet worker kullanılmalıdır.
    
    Örnek kullanım:
        # Geliştirme
        python app_web.py
        
        # Üretim (eventlet ile)
        gunicorn -k eventlet -w 1 -b 0.0.0.0:5001 app_web:application
    """
    application, socketio_instance = _get_app_pair()

    # Ortam tespiti
    flask_env = os.environ.get("FLASK_ENV", "development").lower()
    is_production = flask_env == "production"

    # Otomatik veritabanı yedekleme (etkinlik sırasında veri kaybına karşı).
    # Ayarlanabilir: MEMSKOR_BACKUP_INTERVAL_MIN (vars. 10 dk), MEMSKOR_BACKUP_KEEP (vars. 48).
    try:
        from src.core.backup_scheduler import start_backup_scheduler
        _bk_interval = int(os.environ.get("MEMSKOR_BACKUP_INTERVAL_MIN", "10")) * 60
        _bk_keep = int(os.environ.get("MEMSKOR_BACKUP_KEEP", "48"))
        start_backup_scheduler(socketio_instance, application.datastore, interval_seconds=_bk_interval, keep=_bk_keep)
    except Exception as _bk_err:
        logging.getLogger(__name__).warning("Otomatik yedekleme başlatılamadı: %s", _bk_err)

    if is_production:
        # Üretim modunda direkt çalıştırmayı önle
        logger = logging.getLogger(__name__)
        logger.warning(
            "ÜRETİM MODU: Bu script doğrudan çalıştırılmamalı. "
            "Lütfen gunicorn ile gevent worker kullanın."
        )
        logger.info("Örnek: gunicorn -k geventwebsocket.gunicorn.workers.GeventWebSocketWorker -w 1 -b 0.0.0.0:5001 app_web:application")
        # Yine de çalıştır ama uyarı ver
        socketio_instance.run(application, host="0.0.0.0", port=5001, debug=False)
    else:
        # Geliştirme modu - aynı ağdaki diğer cihazlardan erişim için 0.0.0.0 kullan
        # NOT: Gevent modunda use_reloader=False olmalı (fork hatası önlenir)
        local_ip = _get_local_ip()
        logger = logging.getLogger(__name__)
        logger.info(f"Sunucu başlatılıyor...")
        logger.info(f"Yerel erişim: http://127.0.0.1:5001")
        if local_ip != "127.0.0.1":
            logger.info(f"Ağ erişimi: http://{local_ip}:5001")
        socketio_instance.run(application, host="0.0.0.0", port=5001, debug=True, use_reloader=False)

