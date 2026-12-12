/**
 * Oyun ve turnuva seçimi (/select-event)
 *
 * Oyunlar (sezonlar) kart olarak listelenir; her kartın altında o oyunla açılmış
 * turnuvalar bulunur. Yönetici bir turnuvayı seçer ya da seçtiği oyunla yeni
 * turnuva açar. Oyun turnuvaya bağlıdır: GET /api/games, GET /api/events.
 */
(function () {
  "use strict";

  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    Object.entries(attrs || {}).forEach(([key, value]) => {
      if (value === null || value === undefined || value === false) return;
      if (key === "class") node.className = value;
      else if (key === "text") node.textContent = value;
      else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    });
    (children || []).forEach((child) => child && node.appendChild(child));
    return node;
  }

  function formatDates(dates) {
    const fmt = (iso) => {
      if (!iso) return "";
      const d = new Date(iso);
      return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString("tr-TR");
    };
    const start = fmt(dates && dates.start);
    const end = fmt(dates && dates.end);
    if (start && end && start !== end) return `${start} – ${end}`;
    return start || end || "Tarih girilmemiş";
  }

  async function continueWith(eventId, button) {
    if (button) button.disabled = true;
    try {
      await apiPost("/api/events/active", { id: eventId });
      try { window.localStorage.setItem("active_event_id", String(eventId)); } catch (_) { /* yoksay */ }
      window.location.href = "/dashboard";
    } catch (err) {
      showToast(`Turnuva seçilemedi: ${err.message}`, "error");
      if (button) button.disabled = false;
    }
  }

  async function createEvent(game, input, button) {
    const name = (input.value || "").trim();
    if (!name) {
      showToast("Turnuva adını yazın", "warning");
      input.focus();
      return;
    }
    button.disabled = true;
    try {
      const created = await apiPost("/api/events", { name, game: game.id });
      try { window.localStorage.setItem("active_event_id", String(created.id)); } catch (_) { /* yoksay */ }
      // Ad, kod, tarih ve konum Kurulum sayfasının Etkinlik adımında tamamlanır
      window.location.href = "/setup#step-event";
    } catch (err) {
      showToast(`Turnuva açılamadı: ${err.message}`, "error");
      button.disabled = false;
    }
  }

  function eventRow(event) {
    const button = el("button", {
      class: event.active ? "btn-small" : "btn-small select-event-secondary",
      text: event.active ? "Devam et" : "Bu turnuvaya geç",
      onclick: () => continueWith(event.id, button),
    });
    return el("li", { class: "select-event-row" + (event.active ? " is-active" : "") }, [
      el("div", { class: "select-event-row-main" }, [
        el("span", { class: "select-event-name", text: event.name || `Turnuva ${event.id}` }),
        event.active ? el("span", { class: "select-event-active-badge", text: "Aktif" }) : null,
        el("span", { class: "select-event-dates", text: formatDates(event.dates) }),
      ]),
      button,
    ]);
  }

  function gameCard(game, events, focusNew) {
    const input = el("input", {
      type: "text",
      maxlength: "80",
      placeholder: "Yeni turnuvanın adı",
      "aria-label": `${game.name} için yeni turnuva adı`,
    });
    const createButton = el("button", { class: "btn-small", text: "Yeni turnuva aç" });
    createButton.addEventListener("click", () => createEvent(game, input, createButton));
    input.addEventListener("keydown", (e) => {
      if (e.key === "Enter") createEvent(game, input, createButton);
    });
    if (focusNew) window.setTimeout(() => input.focus(), 0);

    const list = events.length
      ? el("ul", { class: "select-event-list" }, events.map(eventRow))
      : el("p", { class: "placeholder", text: "Bu oyunla açılmış turnuva yok." });

    return el("section", { class: "card select-event-game" + (game.current ? " is-current" : "") }, [
      el("div", { class: "select-event-game-head" }, [
        el("span", { class: "select-event-season", text: game.season }),
        el("h2", { text: game.name }),
        game.current ? el("span", { class: "select-event-current-badge", text: "Güncel sezon" }) : null,
      ]),
      game.description ? el("p", { class: "select-event-game-desc", text: game.description }) : null,
      list,
      el("div", { class: "select-event-new" }, [input, createButton]),
    ]);
  }

  async function load() {
    const container = document.getElementById("select_event_games");
    try {
      const [games, events] = await Promise.all([apiGet("/api/games"), apiGet("/api/events")]);
      const wantsNew = new URLSearchParams(window.location.search).get("new") === "1";
      container.innerHTML = "";
      games.forEach((game) => {
        const gameEvents = events
          .filter((event) => event.game === game.id)
          .sort((a, b) => Number(b.active) - Number(a.active) || b.id - a.id);
        container.appendChild(gameCard(game, gameEvents, wantsNew && game.current));
      });
    } catch (err) {
      container.innerHTML = "";
      container.appendChild(el("p", { class: "error", text: `Turnuvalar yüklenemedi: ${err.message}` }));
    }
  }

  document.addEventListener("DOMContentLoaded", load);
})();
