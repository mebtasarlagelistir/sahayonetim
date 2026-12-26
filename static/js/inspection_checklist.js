/**
 * Robot Teftiş Kontrol Listesi (müfettiş tableti)
 *
 * Madde listesi ve ölçüm eşikleri sunucudan gelir (oyun paketi); bu dosyada oyun
 * kuralı yoktur. Her işaretleme otomatik kaydedilir; sonuç (GEÇTİ / GEÇMEDİ)
 * "Teftişi bitir" ile sunucuda belirlenir.
 *
 * Uçlar: /api/inspection-checklist (bkz. routes/inspection_checklist.py)
 */
(function () {
  "use strict";

  const API = "/api/inspection-checklist";
  const CAN_APPROVE = !!window.IC_CAN_APPROVE;
  const RESULT_LABEL = { passed: "GEÇTİ", failed: "GEÇMEDİ", in_progress: "Sürüyor", not_started: "Başlanmadı" };

  let definition = null;
  let overview = { teams: [], counts: {} };
  let filter = "all";
  let current = null;        // açık takımın sunucudaki son hâli
  let saveTimer = null;
  let pending = { items: {}, measurements: {}, note: undefined };
  let saving = false;

  const $ = (id) => document.getElementById(id);

  function toast(message, type) {
    if (typeof window.showToast === "function") window.showToast(message, type || "info");
    else if (type === "error") window.alert(message);
  }

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (value === null || value === undefined || value === false) return;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    });
    (children || []).forEach((child) => { if (child) node.appendChild(child); });
    return node;
  }

  async function api(path, method, body) {
    const res = await fetch(API + path, {
      method: method || "GET",
      credentials: "same-origin",
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (res.status === 401) {
      // Yönlendirme, kaydedilemeyen işaretler geri konduktan sonra çalışır; böylece tarayıcı
      // sayfadan çıkmadan önce sorar ve son işaretler sessizce kaybolmaz.
      setTimeout(() => { window.location.href = "/login"; }, 0);
      throw new Error("Hesabınız seçili turnuvada yok ya da oturum kapandı");
    }
    if (!res.ok) {
      const err = new Error(data.error || data.message || "İşlem yapılamadı (" + res.status + ")");
      err.data = data;
      throw err;
    }
    return data;
  }

  function formatTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    return isNaN(d) ? iso : d.toLocaleString("tr-TR", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  }

  // ------------------------------------------------------------ takım listesi
  function renderCounts() {
    const c = overview.counts || {};
    const box = $("ic_counts");
    box.innerHTML = "";
    [["passed", "Geçti"], ["failed", "Geçmedi"], ["in_progress", "Sürüyor"], ["not_started", "Başlanmadı"], ["approved", "Onaylı"]]
      .forEach(([key, label]) => {
        box.appendChild(el("div", { class: "ic-count " + key }, [el("b", { text: c[key] || 0 }), el("span", { text: label })]));
      });
  }

  function renderTeams() {
    const box = $("ic_teams");
    const query = ($("ic_search").value || "").trim().toLocaleLowerCase("tr-TR");
    const rows = (overview.teams || []).filter((t) => {
      const state = t.result || "not_started";
      if (filter !== "all" && state !== filter) return false;
      if (!query) return true;
      return (t.number + " " + (t.name || "")).toLocaleLowerCase("tr-TR").includes(query);
    });
    box.innerHTML = "";
    if (!rows.length) {
      box.appendChild(el("p", { class: "ic-muted", text: "Bu filtreye uyan takım yok." }));
      return;
    }
    rows.forEach((t) => {
      const state = t.result || "not_started";
      let stateText = RESULT_LABEL[state];
      if (state === "in_progress") stateText += " · " + t.answered + "/" + t.total;
      if (state === "failed" && (t.failed_items || []).length) stateText += " · " + t.failed_items.join(", ");
      if (t.approved) stateText += " · onaylı";
      if ((t.attempt || 0) > 1) stateText += " · " + t.attempt + ". teftiş";
      box.appendChild(el("button", { type: "button", class: "ic-team " + state, onclick: () => openTeam(t.number) }, [
        el("span", { class: "ic-team-no", text: t.number }),
        el("span", { class: "ic-team-name", text: t.name || "" }),
        el("span", { class: "ic-team-state", text: stateText }),
      ]));
    });
  }

  async function loadOverview() {
    try {
      overview = await api("");
      renderCounts();
      renderTeams();
    } catch (err) {
      $("ic_teams").innerHTML = "";
      $("ic_teams").appendChild(el("p", { class: "ic-muted", text: err.message }));
    }
  }

  // ------------------------------------------------------------ takım ayrıntısı
  function isLocked() {
    const result = current && current.summary.result;
    return result === "passed" || result === "failed";
  }

  function itemState(id) {
    if (pending.items[id]) return pending.items[id];
    return (current.record.items || {})[id] || { status: "", note: "" };
  }

  function measurementValue(id) {
    if (id in pending.measurements) return pending.measurements[id];
    const value = (current.record.measurements || {})[id];
    return value === undefined || value === null ? "" : value;
  }

  function setItem(id, patch) {
    const next = Object.assign({}, itemState(id), patch);
    pending.items[id] = next;
    scheduleSave();
    renderDetail();
  }

  function limitText(spec) {
    const unit = spec.unit ? " " + spec.unit : "";
    if (spec.min !== undefined && spec.max !== undefined) return spec.min + "–" + spec.max + unit;
    if (spec.min !== undefined) return "en az " + spec.min + unit;
    if (spec.max !== undefined) return "en fazla " + spec.max + unit;
    return "";
  }

  function measurementBad(spec, raw) {
    if (raw === "" || raw === null || raw === undefined) return false;
    const value = Number(String(raw).replace(",", "."));
    if (!isFinite(value)) return true;
    return (spec.min !== undefined && value < spec.min) || (spec.max !== undefined && value > spec.max);
  }

  function renderItem(item) {
    const state = itemState(item.id);
    const locked = isLocked();
    const specs = (definition.measurements || []).filter((m) => m.item === item.id);
    const anyBad = specs.some((m) => measurementBad(m, measurementValue(m.id)));
    const choices = [["E", "E", "Uygun"], ["H", "H", "Uygun değil"]];
    if (item.na_allowed) choices.push(["U", "Yok", "Robotta yok"]);

    const row = el("div", {
      class: "ic-item" + (state.status === "H" ? " is-H" : "") + (anyBad && state.status === "E" ? " is-conflict" : ""),
      "data-item": item.id,
    }, [
      el("div", { class: "ic-item-id", text: item.id }),
      el("div", { class: "ic-item-text" }, [
        document.createTextNode(item.text),
        el("span", { class: "ic-item-ref", text: item.ref || "" }),
      ]),
      el("div", { class: "ic-choices", role: "group", "aria-label": "Madde " + item.id + " durumu" },
        choices.map(([value, label, title]) => el("button", {
          type: "button", class: "ic-choice " + value, title: title, text: label,
          "aria-pressed": state.status === value ? "true" : "false",
          disabled: locked,
          onclick: () => setItem(item.id, { status: state.status === value ? "" : value }),
        }))),
    ]);

    const extra = el("div", { class: "ic-extra" });
    specs.forEach((spec) => {
      const raw = measurementValue(spec.id);
      const input = el("input", {
        type: "text", inputmode: "decimal", value: raw, disabled: locked,
        "aria-label": spec.label, "data-measure": spec.id,
      });
      input.addEventListener("change", () => {
        pending.measurements[spec.id] = input.value.trim();
        scheduleSave();
        renderDetail();
      });
      extra.appendChild(el("label", { class: "ic-measure" + (measurementBad(spec, raw) ? " bad" : "") }, [
        el("span", { text: spec.label + ":" }), input, el("small", { text: "(" + limitText(spec) + ")" }),
      ]));
    });
    if (state.status === "H" || state.note) {
      const note = el("input", {
        type: "text", value: state.note || "", disabled: locked, maxlength: "500",
        placeholder: "Müfettiş notu: eksik ya da düzeltilecek nokta", "aria-label": "Madde " + item.id + " notu",
      });
      note.addEventListener("change", () => setItem(item.id, { note: note.value.trim() }));
      extra.appendChild(note);
    }
    if (extra.childNodes.length) row.appendChild(extra);
    return row;
  }

  function localProgress() {
    let total = 0;
    let answered = 0;
    (definition.categories || []).forEach((cat) => (cat.items || []).forEach((item) => {
      total += 1;
      if (itemState(item.id).status) answered += 1;
    }));
    return { total, answered };
  }

  function renderDetail() {
    if (!current) return;
    const focused = document.activeElement;
    const focusKey = focused && (focused.getAttribute("data-measure") || "");
    const summary = current.summary;
    const result = summary.result || "not_started";
    const locked = isLocked();

    $("ic_team_title").textContent = current.team.number + " · " + (current.team.name || "");
    $("ic_team_sub").textContent = [current.team.school, summary.attempt > 1 ? summary.attempt + ". teftiş" : "",
      summary.inspector ? "Müfettiş: " + summary.inspector : ""].filter(Boolean).join(" · ");

    const badges = $("ic_badges");
    badges.innerHTML = "";
    badges.appendChild(el("span", { class: "ic-badge " + result, text: RESULT_LABEL[result] }));
    if (summary.approved) badges.appendChild(el("span", { class: "ic-badge approved", text: "Baş Müfettiş onaylı" }));

    const prog = localProgress();
    $("ic_progress_bar").style.width = (prog.total ? Math.round((prog.answered / prog.total) * 100) : 0) + "%";
    $("ic_progress_text").textContent = prog.answered + " / " + prog.total + " madde işaretlendi";

    const box = $("ic_categories");
    box.innerHTML = "";
    (definition.categories || []).forEach((cat) => {
      box.appendChild(el("div", { class: "ic-category" }, [
        el("h3", { text: cat.id + ". " + cat.title }),
      ].concat((cat.items || []).map(renderItem))));
    });

    const ev = current.evaluation || {};
    const alerts = $("ic_alerts");
    alerts.innerHTML = "";
    (ev.violations || []).forEach((v) => {
      alerts.appendChild(el("div", { class: "ic-alert bad", text: "Ölçüm sınır dışı (madde " + (v.item || "-") + "): " + v.message }));
    });
    if ((ev.conflicts || []).length) {
      alerts.appendChild(el("div", { class: "ic-alert warn",
        text: "Ölçümü sınır dışı olduğu hâlde \"E\" işaretli madde: " + ev.conflicts.join(", ") + ". Maddeyi \"H\" yapın ya da ölçümü düzeltin." }));
    }
    if (result === "passed") {
      alerts.appendChild(el("div", { class: "ic-alert ok",
        text: "Teftiş sonucu: GEÇTİ (" + formatTime(summary.finished_at) + ")." + (summary.approved ? "" : " Baş Robot Müfettişi onayı bekleniyor.") }));
    } else if (result === "failed") {
      alerts.appendChild(el("div", { class: "ic-alert bad",
        text: "Teftiş sonucu: GEÇMEDİ. Uygun olmayan maddeler: " + ((ev.failed_items || []).join(", ") || "ölçüm sınır dışı") +
              ". Takım eksikleri giderince \"Yeniden teftiş\" başlatın." }));
    }

    const note = $("ic_note");
    if (document.activeElement !== note) note.value = pending.note !== undefined ? pending.note : (current.record.note || "");
    note.disabled = locked;

    const history = $("ic_history");
    history.innerHTML = "";
    (current.record.history || []).forEach((h) => {
      history.appendChild(el("li", {
        text: h.attempt + ". teftiş: " + (RESULT_LABEL[h.result] || h.result) +
              ((h.failed_items || []).length ? " (" + h.failed_items.join(", ") + ")" : "") +
              " · " + (h.inspector || "") + " · " + formatTime(h.finished_at),
      }));
    });

    $("ic_finish").hidden = locked;
    $("ic_reopen").hidden = !locked;
    if (CAN_APPROVE) {
      $("ic_approve").hidden = !(result === "passed" && !summary.approved);
      $("ic_unapprove").hidden = !summary.approved;
    }

    $("ic_print_result").textContent = RESULT_LABEL[result];
    $("ic_print_inspector").textContent = summary.inspector || "……";
    $("ic_print_time").textContent = formatTime(summary.finished_at) || "……";
    $("ic_print_approval").textContent = summary.approved ? summary.approved_by : "……";

    if (focusKey) {
      const again = box.querySelector('[data-measure="' + focusKey + '"]');
      if (again) again.focus();
    }
  }

  function setSaveState(text) { $("ic_save_state").textContent = text; }

  function scheduleSave() {
    setSaveState("Kaydediliyor…");
    clearTimeout(saveTimer);
    saveTimer = setTimeout(flushSave, 500);
  }

  function hasPending() {
    return Object.keys(pending.items).length > 0 || Object.keys(pending.measurements).length > 0 || pending.note !== undefined;
  }

  async function flushSave() {
    clearTimeout(saveTimer);
    if (!current || !hasPending()) return true;
    if (saving) { saveTimer = setTimeout(flushSave, 300); return false; }
    saving = true;
    const body = {};
    const sent = pending;
    if (Object.keys(sent.items).length) body.items = sent.items;
    if (Object.keys(sent.measurements).length) body.measurements = sent.measurements;
    if (sent.note !== undefined) body.note = sent.note;
    pending = { items: {}, measurements: {}, note: undefined };
    try {
      current = await api("/" + encodeURIComponent(current.team.number), "PUT", body);
      setSaveState("Kaydedildi " + new Date().toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }));
      saving = false;
      renderDetail();
      if (hasPending()) scheduleSave();
      return true;
    } catch (err) {
      saving = false;
      // Kaydedilemeyen değişiklikleri geri koy (yeni girilenler öncelikli)
      pending = {
        items: Object.assign({}, sent.items, pending.items),
        measurements: Object.assign({}, sent.measurements, pending.measurements),
        note: pending.note !== undefined ? pending.note : sent.note,
      };
      setSaveState("KAYDEDİLEMEDİ: " + err.message);
      toast("Kaydedilemedi: " + err.message, "error");
      return false;
    }
  }

  async function openTeam(number) {
    try {
      current = await api("/" + encodeURIComponent(number));
      pending = { items: {}, measurements: {}, note: undefined };
      $("ic_list_view").hidden = true;
      $("ic_detail_view").hidden = false;
      setSaveState("");
      renderDetail();
      window.scrollTo(0, 0);
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function backToList() {
    if (!(await flushSave())) {
      if (!window.confirm("Son değişiklikler kaydedilemedi. Yine de listeye dönülsün mü?")) return;
    }
    current = null;
    $("ic_detail_view").hidden = true;
    $("ic_list_view").hidden = false;
    loadOverview();
  }

  async function action(path, body, okMessage) {
    if (!current) return;
    if (!(await flushSave())) return;
    try {
      current = await api("/" + encodeURIComponent(current.team.number) + path, "POST", body || {});
      renderDetail();
      if (okMessage) toast(okMessage, "success");
    } catch (err) {
      if (err.data && err.data.evaluation) { current.evaluation = err.data.evaluation; renderDetail(); }
      toast(err.message, "error");
      const first = err.data && err.data.evaluation && (err.data.evaluation.unanswered || [])[0];
      if (first) {
        const row = document.querySelector('[data-item="' + first + '"]');
        if (row) row.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    }
  }

  function finish() {
    const prog = localProgress();
    const failing = [];
    (definition.categories || []).forEach((cat) => (cat.items || []).forEach((item) => {
      if (itemState(item.id).status === "H") failing.push(item.id);
    }));
    const outcome = prog.answered < prog.total ? null : (failing.length ? "GEÇMEDİ (" + failing.join(", ") + ")" : "GEÇTİ");
    if (outcome && !window.confirm("Teftiş bitirilsin mi?\nSonuç: " + outcome)) return;
    action("/finish", {}, "Teftiş bitirildi");
  }

  function bind() {
    $("ic_search").addEventListener("input", renderTeams);
    document.querySelectorAll(".ic-filter").forEach((btn) => btn.addEventListener("click", () => {
      document.querySelectorAll(".ic-filter").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      filter = btn.dataset.filter;
      renderTeams();
    }));
    $("ic_back").addEventListener("click", backToList);
    $("ic_finish").addEventListener("click", finish);
    $("ic_reopen").addEventListener("click", () => {
      if (window.confirm("Yeniden teftiş başlatılsın mı? İşaretler korunur; sonuç ve onay kalkar.")) {
        action("/reopen", {}, "Yeniden teftiş başlatıldı");
      }
    });
    if (CAN_APPROVE) {
      $("ic_approve").addEventListener("click", () => action("/approve", { approved: true }, "Onay verildi"));
      $("ic_unapprove").addEventListener("click", () => action("/approve", { approved: false }, "Onay kaldırıldı"));
    }
    $("ic_print").addEventListener("click", async () => { await flushSave(); window.print(); });
    $("ic_note").addEventListener("change", () => { pending.note = $("ic_note").value.trim(); scheduleSave(); });
    window.addEventListener("beforeunload", (event) => {
      if (hasPending()) { event.preventDefault(); event.returnValue = ""; }
    });
    // Liste açıkken başka tabletlerin girişlerini göster
    setInterval(() => { if (!current && !document.hidden) loadOverview(); }, 10000);
  }

  async function init() {
    bind();
    try {
      const data = await api("/definition");
      definition = data.definition;
    } catch (err) {
      toast(err.message, "error");
      return;
    }
    await loadOverview();
    const wanted = new URLSearchParams(window.location.search).get("team");
    if (wanted) openTeam(wanted);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
