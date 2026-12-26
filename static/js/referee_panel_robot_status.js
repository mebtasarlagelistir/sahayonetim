/**
 * Referee Panel - Robot Status Module
 * 
 * Bu modül robot durumu yönetimi ile ilgili tüm fonksiyonları içerir:
 * - Robot durum butonlarını render etme
 * - Robot durumunu toggle etme
 * - Robot durumunu backend'e kaydetme
 * - Mevcut robot durumlarını yükleme
 */

/**
 * Robot durum butonlarını render eder (referee panel için)
 */
function renderRefereeRobotStatus() {
  if (!currentMatch || !assignedAlliance) {
    const robotStatusEl = qs("referee_robot_status");
    if (robotStatusEl) robotStatusEl.style.display = "none";
    return;
  }
  
  const robotStatusEl = qs("referee_robot_status");
  const robotStatusGrid = qs("referee_robot_status_grid");
  
  if (!robotStatusEl || !robotStatusGrid) return;
  
  // Atanan ittifakın takımlarını al
  const teams = assignedAlliance === "red" ? currentMatch.red_alliance : currentMatch.blue_alliance;
  if (!teams || teams.length === 0) {
    robotStatusEl.style.display = "none";
    return;
  }
  
  // Robot durum bölümünü göster
  robotStatusEl.style.display = "block";
  
  // Geri Dönüştür'de kart puan formundaki alanlardan girilir; buradaki düğmeler SP'yi değiştirmediği
  // için gösterilmez (kırmızı kartlı takım SP almaya devam ediyordu).
  const schemaForm = !!(window.GameForm && window.GameForm.active);
  const cardButtons = (robotIndex, team) => (schemaForm ? "" : `
          <button class="referee-robot-status-btn" data-status="yellow" data-robot="${robotIndex}" data-team="${team}" title="Sarı Kart">🟡</button>
          <button class="referee-robot-status-btn" data-status="red" data-robot="${robotIndex}" data-team="${team}" title="Kırmızı Kart">🔴</button>`);

  // Robot durum butonlarını oluştur
  robotStatusGrid.innerHTML = teams.map((team, index) => {
    const robotIndex = index + 1;
    return `
      <div class="referee-robot-status-item" data-robot="${robotIndex}">
        <div class="referee-robot-status-header">
          <span class="referee-robot-team-number">${team}</span>
          <span class="referee-robot-label">R${robotIndex}</span>
        </div>
        <div class="referee-robot-status-buttons">
          <button class="referee-robot-status-btn" data-status="ready" data-robot="${robotIndex}" data-team="${team}" title="Hazır">✓</button>
          ${cardButtons(robotIndex, team)}
          <button class="referee-robot-status-btn" data-status="dq" data-robot="${robotIndex}" data-team="${team}" title="Diskalifiye">DQ</button>
          <button class="referee-robot-status-btn" data-status="ry" data-robot="${robotIndex}" data-team="${team}" title="Robot Yok">RY</button>
          <button class="referee-robot-status-btn" data-status="bypass" data-robot="${robotIndex}" data-team="${team}" title="Bypass">⏭️</button>
        </div>
      </div>
    `;
  }).join("");
  
  // Event listener'ları ekle
  robotStatusGrid.querySelectorAll(".referee-robot-status-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const status = btn.dataset.status;
      const robotIndex = btn.dataset.robot;
      toggleRefereeRobotStatus(robotIndex, status, btn);
    });
  });
  
  // Mevcut robot durumlarını yükle (eğer varsa)
  if (typeof loadRefereeRobotStatuses === "function") {
    loadRefereeRobotStatuses();
  }
}

/**
 * Robot durumunu toggle eder (referee panel için)
 */
function toggleRefereeRobotStatus(robotIndex, status, button) {
  // Eğer aynı butona tekrar tıklanırsa, seçimi kaldır
  if (button.classList.contains("active")) {
    button.classList.remove("active");
    updateRobotStatus(robotIndex, null); // Durumu temizle
    return;
  }
  
  // Diğer butonları sıfırla (aynı robot için)
  const robotItem = button.closest(".referee-robot-status-item");
  if (robotItem) {
    robotItem.querySelectorAll(".referee-robot-status-btn").forEach(btn => {
      btn.classList.remove("active");
    });
  }
  
  // Seçilen butonu aktif yap
  button.classList.add("active");
  
  // Durumu kaydet
  updateRobotStatus(robotIndex, status);
}

/**
 * Robot durumunu backend'e kaydeder
 *
 * Yalnız basılan robotun durumu gönderilir, sunucu diğer robotun durumunu korur.
 * Bağlantı yoksa durum, puan girişiyle birlikte kendiliğinden yeniden denenir.
 */
async function updateRobotStatus(robotIndex, status) {
  if (!currentMatch || !currentMatch.id || !assignedAlliance) return;
  queueRefRobotStatus(`r${robotIndex}`, status || null);
  await autoSaveScore();
}

/**
 * Mevcut robot durumlarını yükler ve butonlara uygular
 * 
 * ÖNEMLİ: Robot durumları team_statuses formatından okunur (match control ile tutarlılık)
 * Format: team_statuses: { red: { r1: "ready", r2: "yellow" }, blue: {...} }
 * 
 * NOT: Parametre maçın ortak durum kaydını taşımalıdır ({ team_statuses }), ittifakın puan verisini değil.
 */
function loadRefereeRobotStatuses(scoringData = null) {
  if (!currentMatch || !assignedAlliance || !scoringData) return;
  
  // team_statuses formatından robot durumlarını oku
  const teamStatuses = scoringData.team_statuses || {};
  const allianceStatuses = teamStatuses[assignedAlliance] || {};
  const teams = assignedAlliance === "red" ? (currentMatch.red_alliance || []) : (currentMatch.blue_alliance || []);
  const robotCount = Math.max(teams.length, 2);
  
  // Robot durumlarını butonlara uygula (maçtaki tüm robotlar için)
  for (let robotIndex = 1; robotIndex <= robotCount; robotIndex++) {
    const robotKey = `r${robotIndex}`;
    const status = allianceStatuses[robotKey];
    
    if (status) {
      const robotItem = document.querySelector(`.referee-robot-status-item[data-robot="${robotIndex}"]`);
      if (robotItem) {
        const btn = robotItem.querySelector(`.referee-robot-status-btn[data-status="${status}"]`);
        if (btn) {
          // Diğer butonları sıfırla
          robotItem.querySelectorAll(".referee-robot-status-btn").forEach(b => b.classList.remove("active"));
          // Seçili butonu aktif yap
          btn.classList.add("active");
        }
      }
    } else {
      // Durum yoksa, tüm butonları temizle
      const robotItem = document.querySelector(`.referee-robot-status-item[data-robot="${robotIndex}"]`);
      if (robotItem) {
        robotItem.querySelectorAll(".referee-robot-status-btn").forEach(b => b.classList.remove("active"));
      }
    }
  }
}
