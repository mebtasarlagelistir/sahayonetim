/**
 * Şemadan üretilen puan formu (sunucu-yetkili oyunlar, ör. Geri Dönüştür)
 *
 * Form HTML'i sunucuda üretilir (templates/games/_schema_form.html). Bu modül:
 * - form verisini toplar/uygular (kimlik = önek + anahtar),
 * - türetilmiş göstergeleri (ör. top hakkı) şemadaki formülle anında günceller,
 * - robot etiketlerine takım numaralarını yazar,
 * - Maç Kontrol sayfasında puan dökümünü ve SP'yi SUNUCUDAN alır
 *   (POST /api/game/calculate); bu dosyada puan kuralı yoktur.
 *
 * Yalnızca window.GAME_INFO.server_authoritative olduğunda devreye girer;
 * İstanbul ve Su sayfaları bu dosyadan etkilenmez.
 */
(function () {
  "use strict";

  const info = window.GAME_INFO || {};
  const active = !!info.server_authoritative;
  const ALLIANCES = ["red", "blue"];

  function byId(id) {
    return document.getElementById(id);
  }

  function setText(id, value) {
    const el = byId(id);
    if (el) el.textContent = value;
  }

  function formRoot(prefix) {
    return document.querySelector(`[data-game-form][data-prefix="${prefix}"]`);
  }

  // ------------------------------------------------------------ veri toplama
  function collect(prefix) {
    const root = formRoot(prefix);
    const data = {};
    if (!root) return data;
    root.querySelectorAll("input[data-game-field]").forEach((input) => {
      const key = input.dataset.gameField;
      if (input.type === "checkbox") data[key] = input.checked;
      else data[key] = Math.max(0, parseInt(input.value, 10) || 0);
    });
    return data;
  }

  function apply(prefix, data) {
    const root = formRoot(prefix);
    if (!root || !data || typeof data !== "object") return;
    root.querySelectorAll("input[data-game-field]").forEach((input) => {
      const value = data[input.dataset.gameField];
      if (input.type === "checkbox") input.checked = !!value;
      else input.value = Math.max(0, parseInt(value, 10) || 0);
    });
    refreshComputed(prefix);
  }

  function reset(prefix) {
    apply(prefix, {});
    showWarnings(prefix, []);
  }

  // ------------------------------------------------------ türetilmiş alanlar
  function evaluateFormula(formula, data) {
    if (!formula || !Array.isArray(formula.sum)) return 0;
    let value = formula.sum.reduce((total, key) => total + (parseInt(data[key], 10) || 0), 0);
    if (formula.div) value = Math.floor(value / formula.div);
    const bonus = formula.bonus_if;
    if (bonus && (parseInt(data[bonus.field], 10) || 0) >= bonus.gte) value += bonus.add || 0;
    if (typeof formula.max === "number") value = Math.min(value, formula.max);
    return value;
  }

  function refreshComputed(prefix) {
    const root = formRoot(prefix);
    if (!root) return;
    const data = collect(prefix);
    root.querySelectorAll("[data-computed]").forEach((el) => {
      let formula = {};
      try { formula = JSON.parse(el.dataset.formula || "{}"); } catch (_) { formula = {}; }
      const value = evaluateFormula(formula, data);
      const out = el.querySelector(".gf-computed-value");
      if (out) out.textContent = value;
      // Şemada bu göstergeyle sınırlanan sayaçlar (limit_by) aşımda işaretlenir
      root.querySelectorAll(`input[data-limit-by="${el.dataset.computed}"]`).forEach((input) => {
        const field = input.closest(".gf-field");
        if (field) field.classList.toggle("gf-over-limit", (parseInt(input.value, 10) || 0) > value);
      });
    });
  }

  function showWarnings(prefix, warnings) {
    const root = formRoot(prefix);
    const box = root && root.querySelector("[data-game-warnings]");
    if (!box) return;
    box.innerHTML = "";
    (warnings || []).forEach((text) => {
      const p = document.createElement("p");
      p.textContent = text;
      box.appendChild(p);
    });
    box.hidden = !(warnings && warnings.length);
  }

  /** Hakem tabletinde sunucunun hesapladığı ittifak özetini ve uyarıları gösterir. */
  function showLiveSummary(prefix, calc) {
    const box = byId(`${prefix}live_summary`);
    if (box) {
      setText(`${prefix}live_auto`, calc.autonomous_total || 0);
      setText(`${prefix}live_teleop`, calc.teleop_total || 0);
      setText(`${prefix}live_total`, calc.total_score || 0);
      box.hidden = false;
    }
    showWarnings(prefix, (calc.extras || {}).warnings || []);
  }

  function setTeams(prefix, teams) {
    const root = formRoot(prefix);
    if (!root) return;
    root.querySelectorAll("[data-robot-label]").forEach((span) => {
      const index = parseInt(span.dataset.robotLabel, 10);
      const team = (teams || [])[index - 1];
      span.textContent = team ? `R${index} · ${team}` : `Robot ${index}`;
    });
  }

  // ---------------------------------------------- Maç Kontrol: sunucu hesabı
  let lastCalc = null;      // {calculated_scores, ranking_points, winner}
  let calcTimer = null;
  let calcSeq = 0;

  /** Form Skor Düzenle'deyse düzenlenen maç, değilse Maç Kontrol'de yüklü maç. */
  function formMatch() {
    /* eslint-disable no-undef */
    if (typeof isScoreFormInScoreEdit === "function" && isScoreFormInScoreEdit()) return scoreEditSelected;
    return (typeof currentMatch !== "undefined" && currentMatch) || null;
    /* eslint-enable no-undef */
  }

  function matchContext() {
    const match = formMatch();
    return {
      match_type: match ? (match.source === "practice" ? "practice" : (match.match_type || "qualification")) : "qualification",
      red_alliance: match ? (match.red_alliance || []) : [],
      blue_alliance: match ? (match.blue_alliance || []) : [],
    };
  }

  function renderBreakdown(result) {
    if (!result || !result.calculated_scores) return;
    lastCalc = result;
    ALLIANCES.forEach((alliance) => {
      const calc = result.calculated_scores[alliance] || {};
      const breakdown = calc.breakdown || {};
      Object.entries(breakdown).forEach(([section, rows]) => {
        Object.entries(rows || {}).forEach(([key, value]) => setText(`${alliance}_bd_${section}_${key}`, value));
      });
      setText(`${alliance}_auto_total`, calc.autonomous_total || 0);
      setText(`${alliance}_teleop_total`, calc.teleop_total || 0);
      setText(`${alliance}_penalty_total`, calc.penalty_total || 0);
      setText(`${alliance}_received_penalties`, calc.received_from_penalties || 0);
      setText(`${alliance}_received_actions`, calc.received_from_opponent_actions || 0);
      setText(`${alliance}_total_score`, calc.total_score || 0);
      if (formMatch() === currentMatch) setText(`central_${alliance}_score`, calc.total_score || 0); // eslint-disable-line no-undef
      showWarnings(`${alliance}_`, (calc.extras || {}).warnings || []);

      const rp = (result.ranking_points || {})[alliance] || {};
      (info.sp_columns || []).forEach((col) => setText(`${alliance}_ranking_${col.id}`, rp[col.id] || 0));
      setText(`${alliance}_ranking_total`, rp.total || 0);

      // Takım bazında 0 SP (kırmızı kart, maça çıkmama) notu
      const note = byId(`${alliance}_ranking_note`);
      if (note) {
        const ctx = matchContext();
        const zero = (ctx[`${alliance}_alliance`] || [])
          .map((team) => ({ team, rp: ((result.ranking_points || {}).teams || {})[String(team)] }))
          .filter((item) => item.rp && item.rp.zero_reason)
          .map((item) => `${item.team}: 0 SP (${item.rp.zero_reason})`);
        note.textContent = zero.join(" · ");
        note.hidden = zero.length === 0;
      }
    });
  }

  async function calculateNow() {
    const seq = ++calcSeq;
    const body = Object.assign(matchContext(), {
      scoring_data: {
        red: collect("red_"),
        blue: collect("blue_"),
        team_statuses: typeof collectTeamStatuses === "function" ? collectTeamStatuses() : {}, // eslint-disable-line no-undef
      },
    });
    try {
      const result = await apiPost("/api/game/calculate", body); // eslint-disable-line no-undef
      if (seq === calcSeq) renderBreakdown(result); // geç gelen eski yanıtı yoksay
      return result;
    } catch (err) {
      console.warn("Skor hesabı alınamadı:", err);
      return null;
    }
  }

  /** Dökümü sunucudan yeniler (kısa gecikmeyle; art arda girişler tek isteğe iner). */
  function scheduleCalculate() {
    const ctx = matchContext();
    ALLIANCES.forEach((alliance) => {
      refreshComputed(`${alliance}_`);
      setTeams(`${alliance}_`, ctx[`${alliance}_alliance`]);
    });
    if (calcTimer) clearTimeout(calcTimer);
    calcTimer = setTimeout(() => { calcTimer = null; calculateNow(); }, 120);
  }

  /** Bekleyen hesabı hemen yapar; tamamlama ve sonuç gösterme öncesi çağrılır. */
  async function refresh() {
    if (calcTimer) { clearTimeout(calcTimer); calcTimer = null; }
    return calculateNow();
  }

  function resultsPayload(match) {
    if (!match) return {};
    const calc = (lastCalc && lastCalc.calculated_scores) || {};
    const rp = (lastCalc && lastCalc.ranking_points) || {};
    const total = (a) => (calc[a] || {}).total_score || 0;
    // Eşit skorda oyunun beraberlik kuralı yalnız play-off maçlarında uygulanır;
    // kural da bozamazsa maç tekrarlanır. Sıralama maçında beraberlik beraberliktir.
    const type = String(match.match_type || "qualification").toLowerCase();
    const isPlayoff = type === "final" || type === "elimination";
    const tied = total("red") === total("blue");
    const ruleSide = tied && isPlayoff && lastCalc ? (lastCalc.winner || null) : null;
    const winner = total("red") > total("blue") ? "Kırmızı İttifak"
      : total("blue") > total("red") ? "Mavi İttifak"
      : ruleSide === "red" ? "Kırmızı İttifak (eşitlik kuralı)"
      : ruleSide === "blue" ? "Mavi İttifak (eşitlik kuralı)"
      : "Berabere";
    const results = {
      winner,
      red_score: total("red"),
      blue_score: total("blue"),
      winner_side: tied ? ruleSide : (total("red") > total("blue") ? "red" : "blue"),
      decided_by_rule: !!ruleSide,
      needs_replay: tied && isPlayoff && !ruleSide,
    };
    ALLIANCES.forEach((a) => {
      const c = calc[a] || {};
      const data = collect(`${a}_`);
      results[`${a}_auto_total`] = c.autonomous_total || 0;
      results[`${a}_teleop_total`] = c.teleop_total || 0;
      results[`${a}_penalty_total`] = c.penalty_total || 0;
      results[`${a}_sp_result`] = (rp[a] || {}).result || 0;
      results[`${a}_sp_total`] = (rp[a] || {}).total || 0;
      (info.sp_columns || []).forEach((col) => { results[`${a}_sp_${col.id}`] = (rp[a] || {})[col.id] || 0; });
      results[`${a}_yellow_cards`] = data.yellow_card || 0;
      results[`${a}_red_cards`] = ((c.extras || {}).red_cards || []).length;
    });
    return {
      type: "results",
      game: info.id,
      sp_columns: info.sp_columns || [],
      match: {
        match_number: match.match_number,
        match_type: match.match_type || "qualification",
        field_number: match.field_number || 1,
        red_alliance: match.red_alliance || [],
        blue_alliance: match.blue_alliance || [],
      },
      results,
    };
  }

  // ------------------------------------------------------------------ kurulum
  function installMatchControl() {
    if (!formRoot("red_") || !formRoot("blue_")) return;

    // match_control_scoring.js'teki oyuna özgü fonksiyonların yerine geçer.
    window.collectScoringData = (alliance) => collect(`${alliance}_`);
    window.applyScoringDataToInputs = (alliance, data) => apply(`${alliance}_`, data || {});
    window.resetScoringInputs = () => { ALLIANCES.forEach((a) => reset(`${a}_`)); scheduleCalculate(); };
    window.calculateScoreBreakdown = scheduleCalculate;
    window.updateRankingPoints = () => {};
    window.buildMatchResultsPayloadForMatch = resultsPayload;

    document.addEventListener("change", (e) => {
      if (!e.target.matches("[data-game-form] input[data-game-field]")) return;
      scheduleCalculate();
      // Onay kutuları da sayaçlar gibi otomatik kaydedilir
      if (e.target.type === "checkbox" && typeof scheduleAutoSaveScore === "function") scheduleAutoSaveScore(); // eslint-disable-line no-undef
    });
    scheduleCalculate();
  }

  function installGeneric() {
    document.addEventListener("input", (e) => {
      const root = e.target.closest && e.target.closest("[data-game-form]");
      if (root) refreshComputed(root.dataset.prefix);
    });
    document.querySelectorAll("[data-game-form]").forEach((root) => refreshComputed(root.dataset.prefix));
  }

  window.GameForm = {
    active,
    collect,
    apply,
    reset,
    refresh,
    refreshComputed,
    setTeams,
    showWarnings,
    showLiveSummary,
    renderBreakdown,
    lastCalc: () => lastCalc,
  };

  if (!active) return;
  // Bu dosya sayfanın sonunda, form HTML'inden ve diğer modüllerden sonra yüklenir.
  // Kurulum hemen yapılır ki diğer modüllerin DOMContentLoaded işleyicileri
  // oyuna özgü eski fonksiyonları değil buradakileri çağırsın.
  installGeneric();
  installMatchControl();
})();
