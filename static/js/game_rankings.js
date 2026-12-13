/**
 * Oyun tanımından üretilen sıralama tabloları (sunucu-yetkili oyunlar, ör. Geri Dönüştür)
 *
 * Sütunlar sunucudan gelir: SP bileşenleri (data.sp_columns) ve eşitlik bozma
 * ölçütleri (her satırın tie_breaker listesi). Bu dosyada oyun kuralı yoktur.
 * İstanbul ve Su sayfaları kendi sabit tablolarını kullanmaya devam eder.
 *
 * Kullanan sayfalar: /rankings, /ranking-details, /playoff-report.
 */
(function () {
  "use strict";

  const info = window.GAME_INFO || {};
  const active = !!info.server_authoritative;
  const CELL = "padding: 8px; border: 1px solid #e1e4ee;";

  function esc(value) {
    const div = document.createElement("div");
    div.textContent = value === null || value === undefined ? "" : String(value);
    return div.innerHTML;
  }

  function th(label, align) {
    return `<th style="${CELL} text-align: ${align || "center"};">${esc(label)}</th>`;
  }

  function td(value, align, extra) {
    return `<td style="${CELL} text-align: ${align || "center"};${extra || ""}">${value}</td>`;
  }

  function num(value) {
    if (value === null || value === undefined || value === "") return "";
    return typeof value === "number" && !Number.isInteger(value) ? value.toFixed(2) : String(value);
  }

  /** Toplam SP dışındaki eşitlik bozma ölçütleri (sütun başlıkları için). */
  function tieColumns(data, rankings) {
    const fromRow = rankings.length && Array.isArray(rankings[0].tie_breaker) ? rankings[0].tie_breaker : null;
    const list = fromRow || data.tiebreakers || [];
    return list.filter((c) => c.id !== "total_sp").map((c) => ({ id: c.id, label: c.label }));
  }

  function tieValue(row, id) {
    const item = (row.tie_breaker || []).find((c) => c.id === id);
    if (id === "lottery") {
      if (item && item.value !== null && item.value !== undefined) return esc(item.value);
      return row.needs_lottery ? '<span class="gr-lottery-needed">gerekli</span>' : "–";
    }
    return esc(num(item ? item.value : ""));
  }

  /** Bir önceki satırla bu satırı ayıran ilk ölçüt. */
  function decidedBy(prev, row) {
    const a = prev.tie_breaker || [];
    const b = row.tie_breaker || [];
    for (let i = 0; i < Math.min(a.length, b.length); i += 1) {
      if ((a[i].value ?? null) !== (b[i].value ?? null)) return b[i].label || "Ölçüt";
    }
    return row.needs_lottery ? "Kura gerekli" : "Tam eşit";
  }

  /**
   * Sıralama tablosunu (başlık + satırlar) yeniden üretir.
   * opts.detail: kart sayıları ve "Eşitliği bozan" sütunu eklenir.
   */
  function renderTable(table, data, rankings, opts) {
    if (!table) return;
    const detail = !!(opts && opts.detail);
    const spCols = data.sp_columns || info.sp_columns || [];
    const ties = tieColumns(data, rankings);
    const head = [th("Sıra", "left"), th("Takım", "left"), th("Toplam SP")]
      .concat(spCols.map((c) => th(c.label)))
      .concat([th("G"), th("B"), th("M"), th("Oynanan")])
      .concat(ties.map((c) => th(c.label)))
      .concat(detail ? [th("Kırmızı Kart"), th("Sarı Kart"), th("Eşitliği Bozan", "left")] : []);
    let thead = table.querySelector("thead");
    if (!thead) { thead = document.createElement("thead"); table.prepend(thead); }
    thead.innerHTML = `<tr>${head.join("")}</tr>`;
    let tbody = table.querySelector("tbody");
    if (!tbody) { tbody = document.createElement("tbody"); table.appendChild(tbody); }
    if (!rankings.length) {
      tbody.innerHTML = `<tr><td colspan="${head.length}" style="padding: 24px; text-align: center; color: #666;">` +
        "Henüz tamamlanmış sıralama maçı yok. Maçlar tamamlandıkça sıralama burada görünecektir.</td></tr>";
      return;
    }
    tbody.innerHTML = rankings.map((r, idx) => {
      const d = r.ranking_points_detail || {};
      const cells = [td(esc(r.rank), "left"), td(`<strong>${esc(r.team)}</strong>`, "left"), td(esc(r.total_sp))]
        .concat(spCols.map((c) => td(esc(d[c.id] ?? 0))))
        .concat([td(esc(r.wins)), td(esc(r.ties)), td(esc(r.losses)), td(esc(r.matches_played))])
        .concat(ties.map((c) => td(tieValue(r, c.id))))
        .concat(detail ? [td(esc(r.red_cards ?? 0)), td(esc(r.yellow_cards ?? 0)),
          td(esc(idx === 0 ? "-" : decidedBy(rankings[idx - 1], r)), "left")] : []);
      return `<tr${r.needs_lottery ? ' class="gr-needs-lottery"' : ""}>${cells.join("")}</tr>`;
    }).join("");
  }

  /** Bir ittifağın maçtaki SP'si: takım takım (kırmızı kartlı takım 0 alabilir). */
  function allianceSp(rp, teams, spCols) {
    const perTeam = rp.teams || {};
    return (teams || []).map((team) => {
      const t = perTeam[String(team)];
      if (!t) return `${esc(team)}: –`;
      const parts = spCols.map((c) => `${esc(c.short || c.label)}${esc(t[c.id] ?? 0)}`).join(" ");
      const why = t.zero_reason ? ` <span class="gr-zero">(${esc(t.zero_reason)})</span>` : "";
      return `${esc(team)}: <strong>${esc(t.total ?? 0)}</strong> <span class="gr-sp-parts">${parts}</span>${why}`;
    }).join("<br>");
  }

  function formatDate(str) {
    const s = String(str || "").trim();
    if (!s) return "-";
    return /^\d{4}-\d{2}-\d{2}$/.test(s) ? s.split("-").reverse().join(".") : s;
  }

  function formatTime(str) {
    const parts = String(str || "").trim().split(":");
    return parts.length >= 2 ? `${parts[0]}:${parts[1]}` : (str || "-");
  }

  function renderMatches(table, data) {
    if (!table) return;
    const spCols = data.sp_columns || info.sp_columns || [];
    const legend = spCols.map((c) => `${c.short || c.label}: ${c.label.replace(/^SP\s+/, "")}`).join(", ");
    table.querySelector("thead").innerHTML = "<tr>" + [
      th("Maç No", "left"), th("Tarih", "left"), th("Saat", "left"), th("Kırmızı İttifak", "left"), th("Skor"),
      th("Kırmızı SP", "left"), th("Mavi İttifak", "left"), th("Mavi SP", "left"),
    ].join("") + "</tr>";
    const tbody = table.querySelector("tbody");
    const completed = data.completed_matches || [];
    if (!completed.length) {
      tbody.innerHTML = '<tr><td colspan="8" style="padding: 24px; text-align: center; color: #666;">Henüz tamamlanmış maç yok.</td></tr>';
    } else {
      tbody.innerHTML = completed.map((m) => {
        const rp = m.ranking_points || {};
        const score = (m.red_score != null && m.blue_score != null) ? `${m.red_score} - ${m.blue_score}` : "-";
        return "<tr>" + [
          td(esc(m.match_number), "left"), td(esc(formatDate(m.match_date)), "left"), td(esc(formatTime(m.match_time)), "left"),
          td(esc((m.red_alliance || []).join(", ")), "left"), td(esc(score)),
          td(allianceSp(rp, m.red_alliance, spCols), "left", " font-size: 13px;"),
          td(esc((m.blue_alliance || []).join(", ")), "left"),
          td(allianceSp(rp, m.blue_alliance, spCols), "left", " font-size: 13px;"),
        ].join("") + "</tr>";
      }).join("");
    }
    let note = table.parentElement.querySelector(".gr-legend");
    if (!note) {
      note = document.createElement("p");
      note.className = "gr-legend";
      table.parentElement.appendChild(note);
    }
    note.textContent = legend ? `SP kısaltmaları: ${legend}. Koyu sayı takımın o maçtaki toplam SP'sidir.` : "";
  }

  /**
   * Kura kutusu: kura gereken eşitlikleri listeler ve "Kura çek" düğmesini koyar.
   * anchor: kutunun önüne yerleşeceği eleman; reload: kura sonrası çağrılır.
   */
  function renderLottery(anchor, data, reload) {
    if (!anchor || !anchor.parentElement) return;
    let box = document.getElementById("gr_lottery_box");
    if (!box) {
      box = document.createElement("div");
      box.id = "gr_lottery_box";
      box.className = "gr-lottery-box";
      anchor.parentElement.insertBefore(box, anchor);
    }
    const rankings = data.rankings || [];
    const groups = (data.lottery_groups || []).filter((teams) =>
      teams.some((team) => { const row = rankings.find((r) => String(r.team) === String(team)); return row && row.needs_lottery; }));
    if (!data.uses_lottery || !groups.length) {
      box.hidden = true;
      box.innerHTML = "";
      return;
    }
    const pending = data.pending_qualification_matches || 0;
    box.hidden = false;
    box.innerHTML = "";
    const text = document.createElement("div");
    const strong = document.createElement("strong");
    strong.textContent = "Kura gerekli. ";
    text.appendChild(strong);
    text.appendChild(document.createTextNode(
      "Şu takımlar bütün ölçütlerde eşit: " + groups.map((g) => g.join(" = ")).join("; ") + ". " +
      (pending
        ? `Kura, sıralama maçları bitince çekilir (${pending} maç kaldı).`
        : "Kura bir kez çekilir, sonuç kaydedilir ve değiştirilemez.")));
    box.appendChild(text);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn-primary btn-small";
    button.textContent = "Kura çek";
    button.disabled = pending > 0;
    button.addEventListener("click", async () => {
      if (!window.confirm("Eşit takımlar için kura çekilsin mi? Sonuç kaydedilir ve yeniden çekilemez.")) return;
      button.disabled = true;
      try {
        const res = await fetch("/api/match-schedule/rankings/lottery", {
          method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}",
        });
        const body = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(body.error || "Kura çekilemedi");
        const drawn = Object.entries(body.drawn || {}).map(([team, n]) => `${team}: ${n}`).join(", ");
        if (typeof showToast === "function") showToast(drawn ? `Kura çekildi (${drawn})` : "Çekilecek kura yok", "success"); // eslint-disable-line no-undef
        if (typeof reload === "function") reload();
      } catch (err) {
        if (typeof showToast === "function") showToast(err.message, "error"); // eslint-disable-line no-undef
        else window.alert(err.message);
        button.disabled = false;
      }
    });
    box.appendChild(button);
  }

  function tiebreakText(data) {
    return (data.tiebreakers || []).map((c) => c.label).join(" → ");
  }

  window.GameRankings = { active, renderTable, renderMatches, renderLottery, tiebreakText };
})();
