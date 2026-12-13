/**
 * Constants Modülü
 * 
 * Proje genelinde kullanılan sabit değerler bu modülde tanımlanır.
 * Magic number'lar ve hardcoded değerler yerine bu modülden alınmalıdır.
 */

/**
 * Maç kontrolü ile ilgili sabitler
 * NOT: Backend (src/core/constants.py) ile aynı değerler olmalı. Timer kararlı sayar.
 */
const MATCH_CONSTANTS = {
  // Maç zamanlayıcı süreleri (saniye) - OKS 30 sn, SKS 120 sn (eski 90 SKS + 30 Oyun Sonu birleştirildi)
  AUTONOMOUS_DURATION: 30,      // OKS - Otonom
  PREPARE_TELEOP_DURATION: 5,
  DRIVER_CONTROLLED_DURATION: 120,  // SKS - Sürücü kontrollü (tek dönem, oyun sonu dahil)
  END_GAME_DURATION: 30,           // Oyun sonu UYARISI: SKS bitimine 30 sn kala ses efekti (ayrı faz değil)
  POST_MATCH_DURATION: 10,

  // Timer: tüm arayüzlerde akıcı geri sayım için yerel tick aralığı (ms)
  TIMER_TICK_MS: 100,
  // Maç durumları
  // NOT: "end_game" ayrı bir faz değildir; SKS (driver_controlled) içine birleştirildi.
  STATES: {
    idle: "Beklemede",
    autonomous: "Otonom",
    prepare_teleop: "Kontrol Ünitelerinizi Hazırlayınız",
    driver_controlled: "Sürücü Kontrollü",
    post_match: "Maç Sonrası",
    completed: "Tamamlandı"
  }
};

/**
 * Aktif oyunun sürelerini MATCH_CONSTANTS'a uygular.
 * /js/scoring_constants.js (window.GAME_INFO) yüklenince çağrılır; süreler oyun
 * paketinde tanımlıdır (src/core/games/). Çağrılmazsa yukarıdaki varsayılanlar kalır.
 */
function applyGameTimings(info) {
  const t = info && info.timings;
  if (!t) return;
  const num = (v, fallback) => (Number.isFinite(Number(v)) ? Number(v) : fallback);
  MATCH_CONSTANTS.AUTONOMOUS_DURATION = num(t.autonomous, MATCH_CONSTANTS.AUTONOMOUS_DURATION);
  MATCH_CONSTANTS.PREPARE_TELEOP_DURATION = num(t.transition, MATCH_CONSTANTS.PREPARE_TELEOP_DURATION);
  MATCH_CONSTANTS.DRIVER_CONTROLLED_DURATION = num(t.driver, MATCH_CONSTANTS.DRIVER_CONTROLLED_DURATION);
  MATCH_CONSTANTS.END_GAME_DURATION = num(t.endgame_warning, MATCH_CONSTANTS.END_GAME_DURATION);
  MATCH_CONSTANTS.POST_MATCH_DURATION = num(t.post_match, MATCH_CONSTANTS.POST_MATCH_DURATION);
}

/**
 * Oyun sonu uyarısının SKS bitimine kaç saniye kala verileceği.
 * 0: bu oyunda oyun sonu uyarısı yok (ses ve rozet çıkmaz).
 */
function endgameWarnSeconds() {
  const v = Number(MATCH_CONSTANTS.END_GAME_DURATION);
  return Number.isFinite(v) && v >= 0 ? v : 30;
}

if (typeof window !== "undefined" && window.GAME_INFO) {
  applyGameTimings(window.GAME_INFO);
}

/**
 * Network ve API ile ilgili sabitler
 */
const NETWORK_CONSTANTS = {
  // Retry mekanizması
  SSE_RETRY_MAX: 5,
  SSE_RETRY_DELAY_BASE: 1000, // ms
  SSE_RETRY_DELAY_MAX: 30000, // ms
  SSE_RETRY_BACKOFF: 2,
  
  // API retry
  API_RETRY_MAX: 3,
  API_RETRY_DELAY_BASE: 1000, // ms
  API_RETRY_BACKOFF: 2,
  
  // Update interval
  UPDATE_INTERVAL: 3000, // ms
  TIMER_UPDATE_INTERVAL: 1000 // ms
};

/**
 * UI ile ilgili sabitler
 */
const UI_CONSTANTS = {
  // Referee panel check interval
  REFEREE_PANEL_CHECK_INTERVAL: 5000, // 5 saniye
  
  // Toast mesaj süreleri (ms)
  TOAST_DURATION_SUCCESS: 3000,
  TOAST_DURATION_ERROR: 5000,
  TOAST_DURATION_WARNING: 4000,
  TOAST_DURATION_INFO: 3000,
  
  // Clock update interval
  CLOCK_UPDATE_INTERVAL: 1000, // 1 saniye
  
  // Event summary refresh interval
  EVENT_SUMMARY_REFRESH_INTERVAL: 30000 // 30 saniye
};

/**
 * Puanlama ile ilgili sabitler (SCORING_CONSTANTS)
 *
 * ÖNEMLİ: Bu sabitler artık TEK kaynaktan, backend'den gelir.
 * window.SCORING_CONSTANTS, /js/scoring_constants.js tarafından doldurulur
 * (kaynak: src/core/scoring/config.py → ScoringConfig.to_frontend_constants).
 *
 * Puanlama JS'lerini (match_control_scoring.js, referee_panel_scoring.js)
 * kullanan her sayfa, bunlardan ÖNCE şu satırı eklemelidir:
 *     <script src="/js/scoring_constants.js"></script>
 *
 * Puan değerlerini değiştirmek için SADECE config.py düzenlenir; burada
 * elle senkron tutmaya gerek yoktur.
 */
