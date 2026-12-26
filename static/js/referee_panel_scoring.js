/**
 * Referee Panel - Scoring Module
 * 
 * Bu modül skorlama işlemleri ile ilgili tüm fonksiyonları içerir:
 * - Skor yükleme ve uygulama
 * - Otomatik kaydetme (debounce)
 * - Manuel kaydetme
 * - Skor senkronizasyonu
 */

/**
 * Mevcut skorları yükler
 * 
 * @param {boolean} applyScores - Skorları forma uygula mı? (varsayılan: true)
 *                                false ise sadece referee meta'yı günceller
 */
async function loadCurrentScores(applyScores = true) {
  if (!currentMatch || !currentMatch.id) {
    console.warn("loadCurrentScores: currentMatch veya currentMatch.id yok");
    return;
  }
  
  const matchId = currentMatch.id;
  try {
    const data = await withRefRetry(fetchRefScores);
    if (!currentMatch || currentMatch.id !== matchId) return; // yanıt gelene kadar maç değişti
    
    // Atanan ittifakın skorlarını uygula (sadece applyScores=true ise ve kullanıcı input yapmıyorsa)
    if (applyScores && !isUserEditing && !hasUnsavedRefEdits() && assignedAlliance && data && data[assignedAlliance]) {
      applyScoringDataToForm(refScoresOf(data));
      loadRefereeRobotStatuses({ team_statuses: data.team_statuses || {} });
      refFormLoaded = true;
      updateRefFormLock();
    } else if (applyScores && (isUserEditing || hasUnsavedRefEdits())) {
      console.log("loadCurrentScores: Kullanıcı input yapıyor, skorlar uygulanmıyor");
    }

    // Referee meta'yı her zaman güncelle (submit durumu için)
    refereeMeta = (data && data.referee_meta) ? data.referee_meta : {};
    if (typeof updateSubmitStatus === "function") {
      updateSubmitStatus();
    }
  } catch (err) {
    console.error("Load current scores error:", err);
    // Hata durumunda kullanıcıya bilgi ver
    if (typeof showToast === "function") {
      showToast("Skorlar yüklenirken hata oluştu. Lütfen tekrar deneyin.", "warning");
    }
  }
}

/**
 * Hakem puanlama formundaki tüm seçimleri sıfırlar.
 * Yeni maç başladığında önceki maçtan kalan değerler kalmasın diye çağrılır.
 */
function clearRefereeScoringForm() {
  const panel = typeof qs === "function" ? qs("scoring_panel") : document.getElementById("scoring_panel");
  if (!panel) return;
  const inputs = panel.querySelectorAll("input, select");
  inputs.forEach((el) => {
    if (el.type === "checkbox") {
      el.checked = false;
    } else if (el.type === "number" || el.type === "text") {
      el.value = el.getAttribute("min") === null ? "0" : (el.getAttribute("min") || "0");
    }
  });
  if (typeof loadRefereeRobotStatuses === "function") {
    loadRefereeRobotStatuses({});
  }
  // Önceki maçın özeti ve uyarısı da kalmasın
  showRefereeLiveSummary({});
  if (window.GameForm && window.GameForm.active) window.GameForm.refreshComputed("ref_");
}

/**
 * Puanlama verilerini forma uygular
 *
 * Sunucu kaydı bütün form için geçerlidir: kayıtta olmayan alan sıfırlanır. Maç başlatılınca
 * sunucu puanı boşaltır; formda kalan eski değer ilk kayıtta geri yazılırdı.
 *
 * @param {Object} scoringData - Alan → değer
 * @param {Map|null} keepFields - Dokunulmayacak alanlar (hakemin henüz kaydedilmemiş girişleri)
 */
function applyScoringDataToForm(scoringData, keepFields = null) {
  if (!scoringData || typeof scoringData !== "object") {
    console.warn("applyScoringDataToForm: Geçersiz scoringData", scoringData);
    return;
  }
  
  document.querySelectorAll("#scoring_panel input").forEach((input) => {
    const key = input.id.replace("ref_", "");
    if (!input.id || key in scoringData || (keepFields && keepFields.has(key))) return;
    if (input.type === "checkbox") input.checked = false;
    else if (input.type === "number") input.value = 0;
  });

  // Tüm alanları güncelle
  Object.keys(scoringData).forEach(key => {
    try {
      // Robot durumları ittifakın puan verisinden okunmaz: orada yalnız tabletten son gönderilen
      // durum bulunur. Güncel hâli maçın ortak team_statuses kaydındadır (loadRefereeRobotStatuses).
      if (key === "team_statuses") return;
      if (keepFields && keepFields.has(key)) return;
      
      const element = qs(`ref_${key}`);
      if (element) {
        if (element.type === "checkbox") {
          element.checked = !!scoringData[key];
        } else if (element.type === "number") {
          const value = parseInt(scoringData[key]) || 0;
          element.value = value;
        } else {
          element.value = scoringData[key] || 0;
        }
      }
    } catch (err) {
      console.warn(`applyScoringDataToForm: Alan güncellenirken hata (${key}):`, err);
    }
  });
  
  // Şemadan üretilen formda türetilmiş göstergeleri (ör. top hakkı) güncelle
  if (window.GameForm && window.GameForm.active) {
    window.GameForm.refreshComputed("ref_");
  }
}

/**
 * Formdan puanlama verilerini toplar
 */
function collectScoringDataFromForm() {
  const data = {};
  
  // Tüm puanlama alanlarını topla
  const fields = document.querySelectorAll("#scoring_panel input, #scoring_panel select");
  fields.forEach(field => {
    const id = field.id.replace("ref_", "");
    if (field.type === "checkbox") {
      data[id] = field.checked;
    } else if (field.type === "number") {
      data[id] = parseInt(field.value || 0);
    }
  });
  
  return data;
}

// ============================================================================
// Yerel düzenleme dokunulmazlık penceresi (yarış-durumu koruması)
// Hakem skor girerken gelen sunucu "scores" eko'sunun kaydedilmemiş girişi
// ezmesini önler. Hakem duraklayınca senkron sürer (eventual consistency).
// ============================================================================
let lastRefScoreEditAt = 0;
const REF_SCORE_EDIT_GRACE_MS = 2000;
let _pendingRefScores = null;
let _deferredRefApplyTimer = null;

function markRefScoreEdit() {
  lastRefScoreEditAt = Date.now();
}

function isRefScoreEditActive() {
  return hasUnsavedRefEdits() || (Date.now() - lastRefScoreEditAt) < REF_SCORE_EDIT_GRACE_MS;
}

// ============================================================================
// Kaydedilmemiş giriş takibi
// Tabletin bağlantısı koparsa hakemin girdiği değer sunucuya ulaşana kadar formda
// kalır: sunucudan gelen eski puan üzerine yazmaz, kayıt kendiliğinden yeniden denenir.
// Her kayıttan önce sunucudaki puan okunur ve yalnız hakemin değiştirdiği alanlar üzerine
// yazılır: Baş Hakemin düzelttiği ya da yedek tabletten girilen alanlar eski formla ezilmez.
// ============================================================================
const REF_RETRY_MS = 3000;
const REF_BANNER_AFTER_MS = 4000;
const REF_REQUEST_TIMEOUT_MS = 8000;
const REF_ATTEMPTS = 3;
const REF_ATTEMPT_DELAY_MS = 1000;
let refEditSeq = 0; // her yerel değişiklikte artar
let refSavedSeq = 0; // sunucunun kabul ettiği son değişiklik
let refDirtyFields = new Map(); // alan → son değişikliğin sırası (sunucuya ulaşana kadar)
let refWaitingSince = 0; // yanıt beklenen ilk kayıt denemesinin zamanı
let refSyncing = false; // sunucudaki puan yüklenirken form kapalıdır, otomatik kayıt durur
let refFormLoaded = false; // maçın puanı sunucudan gelene kadar form kapalıdır
let refLoadRetryAt = 0;
let refRetryAt = 0;
let refRejectedMessage = ""; // sunucu girişi reddettiyse nedeni
let refPendingStatuses = {}; // { r1: "dq", r2: null }
let refPostQueue = Promise.resolve();

function hasUnsavedRefEdits() {
  return refEditSeq > refSavedSeq;
}

function noteRefEdit(fieldKey) {
  markRefScoreEdit();
  refEditSeq += 1;
  if (fieldKey) refDirtyFields.set(fieldKey, refEditSeq);
  refRetryAt = 0;
  refRejectedMessage = "";
}

function queueRefRobotStatus(robotKey, status) {
  refPendingStatuses[robotKey] = status;
  noteRefEdit();
}

/** Kaydedilmemiş girişi bırakır (maç değiştiğinde ya da hakem sunucudaki puanı istediğinde). */
function discardUnsavedRefEdits() {
  refSavedSeq = refEditSeq;
  refDirtyFields.clear();
  refPendingStatuses = {};
  refRejectedMessage = "";
  refWaitingSince = 0;
  _pendingRefScores = null;
  if (autoSaveTimer) {
    clearTimeout(autoSaveTimer);
    autoSaveTimer = null;
  }
  renderRefUnsavedBanner();
}

/** Ekranda gösterilen maç bitti ya da değişti: kaydedilmemiş giriş varsa hakem uyarılır ve giriş bırakılır. */
function leaveRefMatch() {
  if (hasUnsavedRefEdits() && typeof showToast === "function") {
    showToast("Önceki maçın son girişi kaydedilemedi. Baş Hakeme bildirin.", "error");
  }
  discardUnsavedRefEdits();
  isAutoSaving = false;
  isUserEditing = false;
  if (userEditingTimeout) {
    clearTimeout(userEditingTimeout);
    userEditingTimeout = null;
  }
  refFormLoaded = false;
  refLoadRetryAt = Date.now() + REF_RETRY_MS;
  updateRefFormLock();
}

/**
 * Sunucudaki puan gelmeden forma dokunulursa sayaç 0'dan artar ve gerçek değerin üzerine yazar;
 * bu yüzden yükleme sürerken form dokunmaya kapatılır.
 */
function updateRefFormLock() {
  const panel = document.getElementById("scoring_panel");
  if (panel) panel.classList.toggle("ref-form-loading", !refFormLoaded || refSyncing);
}

/**
 * Tek denemelik istek. Ortak yardımcının (apiPost) kendi yeniden denemesi kullanılmaz: aynı eski
 * içeriği yollar ve araya giren düzeltmeyi ezer. Yanıt gelmezse istek kesilir, sıra tıkanmaz.
 */
function refRequest(url, body) {
  const options = body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : { method: "GET" };
  if (typeof AbortSignal !== "undefined" && AbortSignal.timeout) {
    options.signal = AbortSignal.timeout(REF_REQUEST_TIMEOUT_MS);
  }
  return apiCall(url, options, 1);
}

/** Bağlantı hatasında kısa aralıklarla yeniden dener; her denemede send baştan çalışır. */
async function withRefRetry(send) {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return await send();
    } catch (err) {
      if (attempt >= REF_ATTEMPTS || !isRefNetworkError(err)) throw err;
      await new Promise((resolve) => setTimeout(resolve, REF_ATTEMPT_DELAY_MS));
    }
  }
}

async function fetchRefScores() {
  if (!currentMatch) throw new Error("Aktif maç bulunamadı");
  const source = currentMatch.match_source || "schedule";
  return refRequest(`/api/referee/score/get/${currentMatch.id}?source=${encodeURIComponent(source)}`);
}

/** Sunucu yanıtından bu tabletin ittifakına ait alan → değer sözlüğü */
function refScoresOf(data) {
  const own = (data && data[assignedAlliance]) || {};
  return own.scoring_data || own;
}

function isRefNetworkError(err) {
  const message = (err && err.message) || "";
  const timedOut = !!err && (err.name === "TimeoutError" || err.name === "AbortError");
  return navigator.onLine === false || timedOut || err instanceof TypeError || (err && err.status >= 500) || message.startsWith("Server error");
}

function refErrorText(err, fallback) {
  if (isRefNetworkError(err)) return "Sunucuya ulaşılamadı. Bağlantı gelince yeniden deneyin.";
  if (err?.status === 401) return "Hesabınız seçili turnuvada yok ya da oturum kapandı. Yöneticiye haber verin.";
  return err?.response?.error || err?.message || fallback;
}

function renderRefUnsavedBanner() {
  const banner = document.getElementById("ref_unsaved_banner");
  if (!banner) return;
  const waiting = hasUnsavedRefEdits() && refWaitingSince > 0 && Date.now() - refWaitingSince >= REF_BANNER_AFTER_MS;
  banner.hidden = !waiting && !refRejectedMessage;
  if (banner.hidden) return;
  banner.textContent = refRejectedMessage
    ? `Son giriş kaydedilemedi: ${refRejectedMessage}`
    : "Son giriş henüz kaydedilemedi. Bağlantı gelince kendiliğinden kaydedilir. Sayfayı yenilemeyin.";
}

/** Tabletin istekleri sıraya girer: biri bitmeden sonraki gönderilmez. */
function enqueueRefRequest(send) {
  const run = refPostQueue.then(send, send);
  refPostQueue = run.catch(() => {});
  return run;
}

/**
 * Formdaki güncel değerleri sunucuya yazar. İstekler sıraya girer: yeniden denenen eski bir
 * istek, sonradan gönderilen yeni değerin üzerine yazamaz.
 *
 * @param {boolean} force - Kaydedilmemiş giriş yoksa da gönder (Skorları Kaydet düğmesi)
 */
function postRefScore(force = false) {
  const matchId = currentMatch.id;
  return enqueueRefRequest(() => sendRefScore(matchId, force));
}

async function sendRefScore(matchId, force) {
  // Sırada beklerken önceki istek bu girişi kaydettiyse yeniden gönderilmez: "Maç Girişini Bitir"
  // isteğinden sonra ulaşan gereksiz kayıt, bitirme işaretini kaldırır.
  if (!force && !hasUnsavedRefEdits()) return null;
  if (!refWaitingSince) refWaitingSince = Date.now();
  try {
    return await withRefRetry(() => saveRefFormOnce(matchId));
  } catch (err) {
    if (!currentMatch || currentMatch.id !== matchId) throw err; // önceki maçın hatası yeni maçı etkilemez
    if (isRefNetworkError(err)) {
      refRetryAt = Date.now() + REF_RETRY_MS;
      refRejectedMessage = "";
    } else if (err.status === 401) {
      // Turnuva değişmiş olabilir: geri alınınca giriş kendiliğinden kaydedilsin
      refRetryAt = Date.now() + REF_RETRY_MS;
      refRejectedMessage = hasUnsavedRefEdits()
        ? `${refErrorText(err)} Düzelince giriş kendiliğinden kaydedilir, sayfayı kapatmayın.`
        : "";
    } else {
      // Sunucu girişi reddetti: aynı isteği yinelemek işe yaramaz, hakem nedeni görsün
      refRetryAt = Infinity;
      refRejectedMessage = hasUnsavedRefEdits() ? refErrorText(err, "bilinmeyen hata") : "";
    }
    throw err;
  } finally {
    renderRefUnsavedBanner();
  }
}

/** Sunucudaki puanı okur, hakemin kaydedilmemiş alanlarını üzerine koyar ve gönderir. */
async function saveRefFormOnce(matchId) {
  const checkMatch = () => {
    if (!currentMatch || currentMatch.id !== matchId) throw new Error("Maç değişti, giriş kaydedilmedi");
  };
  checkMatch();
  const latest = await fetchRefScores();
  checkMatch();
  applyScoringDataToForm(refScoresOf(latest), refDirtyFields);

  const seq = refEditSeq;
  const statuses = { ...refPendingStatuses };
  const scoringData = collectScoringDataFromForm();
  if (Object.keys(statuses).length > 0) {
    scoringData.team_statuses = { [assignedAlliance]: statuses };
  }
  const result = await refRequest("/api/referee/score/update", {
    match_id: matchId,
    alliance: assignedAlliance,
    scoring_data: scoringData,
    match_source: currentMatch.match_source || "schedule"
  });
  if (currentMatch && currentMatch.id === matchId) {
    Object.keys(statuses).forEach((key) => {
      if (refPendingStatuses[key] === statuses[key]) delete refPendingStatuses[key];
    });
    refDirtyFields.forEach((editSeq, key) => {
      if (editSeq <= seq) refDirtyFields.delete(key);
    });
    refSavedSeq = Math.max(refSavedSeq, seq);
    refRejectedMessage = "";
    refWaitingSince = 0;
    if (!hasUnsavedRefEdits()) _pendingRefScores = null; // kayıttan önce gelmiş eski puan artık uygulanmaz
  }
  return result;
}

// Kaydedilemeyen girişi bağlantı gelene kadar yeniden dener ve hakemi uyarır
setInterval(() => {
  if (currentMatch && !refFormLoaded && Date.now() >= refLoadRetryAt) {
    refLoadRetryAt = Date.now() + REF_RETRY_MS;
    loadCurrentScores(true);
  }
  if (!hasUnsavedRefEdits() || refSyncing) return;
  renderRefUnsavedBanner();
  if (!autoSaveTimer && !isAutoSaving && Date.now() >= refRetryAt) autoSaveScore();
}, 1000);

/**
 * Sunucudan gelen skorları forma uygular; hakem aktif giriş yapıyorsa ezmez,
 * pencere bitince en güncel uzak skoru uygular.
 */
function applyRemoteRefScores(scoringData) {
  if (!scoringData) return;
  if (isRefScoreEditActive()) {
    _pendingRefScores = scoringData;
    if (_deferredRefApplyTimer) clearTimeout(_deferredRefApplyTimer);
    _deferredRefApplyTimer = setTimeout(function reapply() {
      _deferredRefApplyTimer = null;
      if (isRefScoreEditActive()) {
        _deferredRefApplyTimer = setTimeout(reapply, REF_SCORE_EDIT_GRACE_MS);
        return;
      }
      const s = _pendingRefScores;
      _pendingRefScores = null;
      if (s && typeof applyScoringDataToForm === "function") applyScoringDataToForm(s);
    }, REF_SCORE_EDIT_GRACE_MS + 100);
    return;
  }
  _pendingRefScores = null;
  if (typeof applyScoringDataToForm === "function") applyScoringDataToForm(scoringData);
}

if (typeof window !== "undefined") {
  window.applyRemoteRefScores = applyRemoteRefScores;
  window.markRefScoreEdit = markRefScoreEdit;
}

/**
 * Otomatik kaydetme için zamanlayıcı ayarlar (debounce)
 */
function scheduleAutoSave(field) {
  // Yerel düzenlemeyi işaretle (gelen eko'nun bu girişi ezmesini önler)
  noteRefEdit(field && field.id ? field.id.replace("ref_", "") : null);
  // Önceki timer'ı iptal et
  if (autoSaveTimer) {
    clearTimeout(autoSaveTimer);
  }

  // Yeni timer başlat
  autoSaveTimer = setTimeout(() => {
    autoSaveTimer = null;
    autoSaveScore();
  }, AUTO_SAVE_DELAY);
}

/**
 * Şemadan üretilen formda (Geri Dönüştür) sunucunun hesapladığı ittifak özetini
 * ve uyarıları tablette gösterir. Eski oyunun formunda etkisizdir.
 */
function showRefereeLiveSummary(calc) {
  if (!calc || typeof calc !== "object") return;
  if (window.GameForm && window.GameForm.active && typeof window.GameForm.showLiveSummary === "function") {
    window.GameForm.showLiveSummary("ref_", calc);
  }
}

/**
 * Skorları otomatik olarak kaydeder (kullanıcıya bildirim göstermez)
 */
async function autoSaveScore() {
  if (isAutoSaving) return; // Zaten kaydediliyorsa bekle
  if (!currentMatch || !currentMatch.id) return;
  if (!assignedAlliance) return;
  
  isAutoSaving = true;
  try {
    const result = await postRefScore();
    
    // Otomatik kaydetmede toast gösterme (kullanıcıyı rahatsız etmemek için)
    // Sadece console'da log
    console.log("Skorlar otomatik olarak kaydedildi", {
      matchId: currentMatch.id,
      alliance: assignedAlliance,
      calculatedScore: result?.calculated_score
    });
    showRefereeLiveSummary(result && result.calculated);
    
    // Kaydetme başarılı olduktan sonra kısa bir süre daha "editing" modunda kal
    // (WebSocket'ten gelen güncellemeleri ignore etmek için)
    if (typeof isUserEditing !== "undefined") {
      isUserEditing = true;
      if (typeof userEditingTimeout !== "undefined" && userEditingTimeout) {
        clearTimeout(userEditingTimeout);
      }
      if (typeof USER_EDITING_TIMEOUT !== "undefined") {
        userEditingTimeout = setTimeout(() => {
          isUserEditing = false;
          console.log("autoSaveScore: Kaydetme sonrası bekleme süresi doldu, skor güncellemeleri tekrar aktif");
        }, USER_EDITING_TIMEOUT);
      }
    }
  } catch (err) {
    console.error("Auto save score error:", err);
    // Giriş kaydedilmemiş sayılır: uyarı şeridi görünür, zamanlayıcı yeniden dener
  } finally {
    isAutoSaving = false;
  }
}

/**
 * Skorları kaydeder (manuel kaydetme - toast gösterir)
 */
async function saveScore() {
  if (!currentMatch || !currentMatch.id) {
    if (typeof showToast === "function") {
      showToast("Aktif maç bulunamadı", "error");
    }
    return;
  }
  
  if (!assignedAlliance) {
    if (typeof showToast === "function") {
      showToast("İttifak seçilmedi", "error");
    }
    return;
  }
  
  // Değişiklik yokken basılan Kaydet, bitirilmiş girişi ve Baş Hakem onayını geri açmasın
  if (!hasUnsavedRefEdits() && refereeMeta?.[assignedAlliance]?.submitted) {
    if (typeof showToast === "function") showToast("Skorlar kayıtlı, maç girişi tamamlandı", "success");
    return;
  }
  
  // Otomatik kaydetme timer'ını iptal et (manuel kaydetme öncelikli)
  if (autoSaveTimer) {
    clearTimeout(autoSaveTimer);
    autoSaveTimer = null;
  }
  
  try {
    const result = await postRefScore(true);
    
    showRefereeLiveSummary(result && result.calculated);
    if (result && result.calculated_score !== undefined) {
      if (typeof showToast === "function") {
        showToast(`Skorlar kaydedildi (Toplam: ${result.calculated_score} puan)`, "success");
      }
    } else {
      if (typeof showToast === "function") {
        showToast("Skorlar kaydedildi", "success");
      }
    }
    
    // Kaydetme başarılı olduktan sonra kısa bir süre daha "editing" modunda kal
    // (WebSocket'ten gelen güncellemeleri ignore etmek için)
    if (typeof isUserEditing !== "undefined") {
      isUserEditing = true;
      if (typeof userEditingTimeout !== "undefined" && userEditingTimeout) {
        clearTimeout(userEditingTimeout);
      }
      if (typeof USER_EDITING_TIMEOUT !== "undefined") {
        userEditingTimeout = setTimeout(() => {
          isUserEditing = false;
          console.log("saveScore: Kaydetme sonrası bekleme süresi doldu, skor güncellemeleri tekrar aktif");
        }, USER_EDITING_TIMEOUT);
      }
    }
    
    // loadCurrentScores çağrılmasın - kullanıcının girdileri korunmalı
    // Sadece referee meta'yı güncelle (submit durumu için)
    await loadCurrentScores(false); // applyScores=false: Sadece referee meta güncellenir, skorlar uygulanmaz
  } catch (err) {
    console.error("Save score error:", err);
    const errorMsg = refErrorText(err, "Skor kaydedilirken hata oluştu");
    if (typeof showToast === "function") {
      showToast(errorMsg, "error");
    }
  }
}

/**
 * Skorları senkronize eder (backend'den çeker)
 * 
 * Kullanıcı tarafından manuel olarak çağrıldığında skorları uygular.
 * Ancak kullanıcı input yapıyorsa uyarı verir.
 */
async function syncScore() {
  if (!currentMatch || !currentMatch.id || !assignedAlliance) {
    if (typeof showToast === "function") showToast("Aktif maç bulunamadı", "error");
    return;
  }
  if (hasUnsavedRefEdits()) {
    const ok = window.confirm("Kaydedilmemiş girişiniz var. Sunucudaki puanlar yüklenirse bu giriş silinir. Devam edilsin mi?");
    if (!ok) return;
  } else if (isUserEditing) {
    if (typeof showToast === "function") {
      showToast("Input yaparken senkronizasyon yapılamaz. Lütfen önce kaydedin veya bekleyin.", "warning");
    }
    return;
  }
  
  const matchId = currentMatch.id;
  if (autoSaveTimer) {
    clearTimeout(autoSaveTimer);
    autoSaveTimer = null;
  }
  refSyncing = true;
  updateRefFormLock();
  try {
    const data = await enqueueRefRequest(() => withRefRetry(fetchRefScores));
    if (!currentMatch || currentMatch.id !== matchId) return;
    // Giriş ancak sunucudaki puan elimize ulaştıktan sonra bırakılır
    discardUnsavedRefEdits();
    isUserEditing = false;
    refFormLoaded = true;
    clearRefereeScoringForm();
    applyScoringDataToForm(refScoresOf(data));
    loadRefereeRobotStatuses({ team_statuses: data.team_statuses || {} });
    refereeMeta = data.referee_meta || {};
    if (typeof updateSubmitStatus === "function") updateSubmitStatus();
    if (typeof showToast === "function") showToast("Skorlar senkronize edildi", "success");
  } catch (err) {
    console.error("Sync score error:", err);
    if (typeof showToast === "function") {
      showToast(`Skorlar yüklenemedi, girişiniz duruyor. ${refErrorText(err, "")}`.trim(), "error");
    }
  } finally {
    refSyncing = false;
    updateRefFormLock();
  }
}
