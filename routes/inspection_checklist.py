"""
Robot Teftiş Kontrol Listesi Route'ları

Müfettiş tabletinde madde madde doldurulan dijital teftiş çizelgesi.
Madde listesi ve ölçüm eşikleri etkinliğin oyun paketinden gelir; oyunun
kontrol listesi yoksa (İstanbul ve Su) uçlar "available: false" döner ve
eski randevu/durum takibi aynen kullanılır.

Uçlar (hepsi /api altında):
    GET  /inspection-checklist/definition       oyunun kontrol listesi
    GET  /inspection-checklist                  bütün takımların özeti
    GET  /inspection-checklist/<takım>          bir takımın kaydı + değerlendirme
    PUT  /inspection-checklist/<takım>          maddeleri/ölçümleri kaydet (otomatik kayıt)
    POST /inspection-checklist/<takım>/finish   teftişi bitir (GEÇTİ / GEÇMEDİ)
    POST /inspection-checklist/<takım>/reopen   yeniden teftiş
    POST /inspection-checklist/<takım>/approve  Baş Robot Müfettişi onayı (onayı kaldırma dahil)
    GET  /inspection-checklist/match-check      maçtaki takımların teftiş durumu (maç kapısı)
    POST /inspection-checklist/match-override   Baş Hakem kararıyla maçı teftiş kapısından geçir

Maç kapısı: `blocked_teams_for_match` Maç Kontrol'ün maç başlatma ucunda da kullanılır.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from flask import jsonify, render_template, request, session

from src.core import inspection_checklist as checklist
from src.core.games import get_game_for_event

logger = logging.getLogger(__name__)

PLAYING_STATUSES = {"ready", "bypass"}  # sahaya çıkan robotlar (DQ ve "Robot Yok" oynamaz)


def get_definition(datastore, event_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
    """Etkinliğin oyununa ait kontrol listesi; oyunun listesi yoksa None."""
    try:
        return get_game_for_event(datastore, event_id).inspection_checklist()
    except Exception as err:  # oyun paketi yüklenemese de teftiş dışı akış bozulmasın
        logger.warning("Teftiş kontrol listesi okunamadı: %s", err)
        return None


def gate_active(datastore, event_id: int) -> bool:
    """
    Maç kapısı yalnızca dijital kontrol listesi fiilen kullanılıyorsa çalışır:
    oyunun listesi var ve bu etkinlikte en az bir takımın teftiş kaydı açılmış.
    Kâğıt çizelgeyle çalışılan etkinlikte kapı devreye girmez.
    """
    return bool(get_definition(datastore, event_id)) and datastore.count_inspection_checklists(event_id) > 0


def blocked_teams_for_match(datastore, event_id: int, match: Dict[str, Any],
                            team_statuses: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """
    Maçta sahaya çıkacak ama teftişi GEÇMEMİŞ ya da Baş Robot Müfettişi onayı olmayan takımlar.

    team_statuses verilirse yalnız "Hazır"/"Bypass" işaretli robotlar denetlenir.
    Dönen liste boşsa maç teftiş açısından başlatılabilir.
    """
    if not gate_active(datastore, event_id):
        return []
    definition = get_definition(datastore, event_id)
    records = datastore.list_inspection_checklists(event_id)
    statuses = team_statuses if isinstance(team_statuses, dict) else {}
    blocked = []
    for alliance in ("red", "blue"):
        alliance_statuses = statuses.get(alliance) if isinstance(statuses.get(alliance), dict) else {}
        for idx, team in enumerate(match.get(f"{alliance}_alliance") or [], start=1):
            status = alliance_statuses.get(f"r{idx}")
            if statuses and status not in PLAYING_STATUSES:
                continue
            summary = checklist.summarize(records.get(str(team)), definition)
            if summary["result"] != checklist.RESULT_PASSED or not summary["approved"]:
                blocked.append({"team": str(team), "alliance": alliance, "result": summary["result"]})
    return blocked


def find_override(datastore, event_id: int, match_id: Any) -> Optional[Dict[str, Any]]:
    """Bu maç için kayıtlı Baş Hakem kararı (yoksa None)."""
    overrides = (datastore.get_event() or {}).get("inspection_overrides") or []
    for entry in reversed(overrides):
        if isinstance(entry, dict) and str(entry.get("match_id")) == str(match_id):
            return entry
    return None


RESULT_LABELS = {None: "teftişe başlanmadı", "in_progress": "teftiş sürüyor", "failed": "teftişten geçmedi",
                 "passed": "teftişi geçti, Baş Robot Müfettişi onayı yok"}


def blocked_message(blocked: List[Dict[str, Any]]) -> str:
    parts = [f"{b['team']} ({RESULT_LABELS.get(b['result'], b['result'])})" for b in blocked]
    return "Teftişi tamamlanmamış takım var: " + ", ".join(parts) + "."


def register_inspection_checklist_routes(bp, datastore, require_login, require_match_operator, require_roles):
    """
    Teftiş kontrol listesi uçlarını Blueprint'e kaydeder (url_prefix: /api).

    require_match_operator: Maç Kontrol'ü kullanan hesaplar (Skor Tutucu, saha
    yöneticisi, etkinlik yöneticisi). Teftiş kapısı yalnız oradan, gerekçeyle aşılır.
    """

    inspector_only = require_roles("mufettis", "bas_mufettis")
    head_only = require_roles("bas_mufettis")

    def _context():
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return None, None, (jsonify({"error": "Aktif etkinlik yok"}), 400)
        definition = get_definition(datastore, event_id)
        if not definition:
            return event_id, None, (jsonify({"error": "Bu turnuvanın oyununda dijital teftiş kontrol listesi yok"}), 404)
        return event_id, definition, None

    def _team(team_number: str):
        number = str(team_number).strip()
        return next((t for t in datastore.get_teams() if str(t.get("number") or "").strip() == number), None)

    def _payload(team, record, definition):
        record = record or {}
        return {
            "team": {"number": team.get("number"), "name": team.get("name") or "", "school": team.get("school") or ""},
            "record": {
                "items": record.get("items") or {},
                "measurements": record.get("measurements") or {},
                "note": record.get("note") or "",
                "history": record.get("history") or [],
                "started_at": record.get("started_at"),
            },
            "summary": checklist.summarize(record or None, definition),
            "evaluation": checklist.evaluate(definition, record.get("items"), record.get("measurements")),
        }

    @bp.get("/inspection-checklist/definition")
    @require_login
    def checklist_definition():
        event_id = datastore.get_active_event_id()
        definition = get_definition(datastore, event_id) if event_id is not None else None
        if not definition:
            return jsonify({"available": False})
        return jsonify({"available": True, "definition": definition})

    @bp.get("/inspection-checklist")
    @require_login
    def checklist_overview():
        event_id, definition, error = _context()
        if error:
            return error
        records = datastore.list_inspection_checklists(event_id)
        teams = []
        for team in sorted(datastore.get_teams(), key=lambda t: str(t.get("number") or "")):
            number = str(team.get("number") or "").strip()
            if not number:
                continue
            teams.append({
                "number": number,
                "name": team.get("name") or "",
                "school": team.get("school") or "",
                **checklist.summarize(records.get(number), definition),
            })
        counts = {"passed": 0, "failed": 0, "in_progress": 0, "not_started": 0, "approved": 0}
        for row in teams:
            counts[row["result"] or "not_started"] += 1
            if row["approved"]:
                counts["approved"] += 1
        return jsonify({"teams": teams, "counts": counts, "title": definition.get("title"),
                        "gate_active": gate_active(datastore, event_id)})

    @bp.get("/inspection-checklist/match-check")
    @require_login
    def checklist_match_check():
        """Maç başlatılmadan önce: sahaya çıkacak takımlardan teftişten geçmeyen var mı?"""
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"gate_active": False, "blocked": []})
        match_id = request.args.get("match_id", type=int)
        source = (request.args.get("source") or "schedule").strip()
        if source != "schedule" or not match_id or not gate_active(datastore, event_id):
            return jsonify({"gate_active": False, "blocked": []})
        match = next((m for m in datastore.get_match_schedule(event_id=event_id) if m["id"] == match_id), None)
        if not match:
            return jsonify({"error": "Maç bulunamadı"}), 404
        statuses = {}
        for alliance in ("red", "blue"):
            raw = request.args.get(f"{alliance}_statuses") or ""
            if raw:
                statuses[alliance] = {f"r{i}": s for i, s in enumerate(raw.split(","), start=1)}
        blocked = blocked_teams_for_match(datastore, event_id, match, statuses or None)
        override = find_override(datastore, event_id, match_id)
        return jsonify({
            "gate_active": True,
            "blocked": blocked,
            "message": blocked_message(blocked) if blocked else "",
            "override": override,
        })

    @bp.post("/inspection-checklist/match-override")
    @require_login
    @require_match_operator
    def checklist_match_override():
        """Baş Hakem kararıyla, teftişten geçmemiş takımı olan maçın başlatılmasına izin verir."""
        event_id = datastore.get_active_event_id()
        if event_id is None:
            return jsonify({"error": "Aktif etkinlik yok"}), 400
        data = request.get_json(silent=True) or {}
        match_id = data.get("match_id")
        reason = str(data.get("reason") or "").strip()
        if not match_id:
            return jsonify({"error": "match_id gerekli"}), 400
        if len(reason) < 5:
            return jsonify({"error": "Gerekçe yazılmalı (en az 5 karakter)"}), 400
        match = next((m for m in datastore.get_match_schedule(event_id=event_id) if m["id"] == match_id), None)
        if not match:
            return jsonify({"error": "Maç bulunamadı"}), 404
        blocked = blocked_teams_for_match(datastore, event_id, match, data.get("team_statuses"))
        entry = {
            "match_id": match_id,
            "match_number": match.get("match_number"),
            "match_type": match.get("match_type"),
            "teams": [b["team"] for b in blocked],
            "reason": reason[:500],
            "user": session.get("user", "?"),
            "at": datetime.now().isoformat(timespec="seconds"),
        }
        overrides = list((datastore.get_event() or {}).get("inspection_overrides") or [])
        overrides.append(entry)
        datastore.update_event_data(event_id, {"inspection_overrides": overrides})
        logger.warning("Teftiş kapısı Baş Hakem kararıyla aşıldı: %s", entry)
        return jsonify({"ok": True, "override": entry})

    @bp.get("/inspection-checklist/<team_number>")
    @require_login
    def checklist_get(team_number):
        event_id, definition, error = _context()
        if error:
            return error
        team = _team(team_number)
        if not team:
            return jsonify({"error": "Takım bulunamadı"}), 404
        record = datastore.get_inspection_checklist(team["number"], event_id=event_id)
        return jsonify(_payload(team, record, definition))

    @bp.put("/inspection-checklist/<team_number>")
    @require_login
    @inspector_only
    def checklist_save(team_number):
        event_id, definition, error = _context()
        if error:
            return error
        team = _team(team_number)
        if not team:
            return jsonify({"error": "Takım bulunamadı"}), 404
        data = request.get_json(silent=True) or {}
        record = datastore.get_inspection_checklist(team["number"], event_id=event_id) or {}
        if record.get("result") in (checklist.RESULT_PASSED, checklist.RESULT_FAILED):
            return jsonify({"error": "Teftiş bitirilmiş. Değişiklik için \"Yeniden teftiş\" başlatın."}), 409
        fields: Dict[str, Any] = {"inspector": session.get("user", "?")}
        if "items" in data:
            # Gönderilen maddeler kayıttakilerin üzerine yazılır (kısmi kayıt desteklenir)
            merged = dict(record.get("items") or {})
            merged.update(data["items"] if isinstance(data["items"], dict) else {})
            fields["items"] = checklist.clean_items(definition, merged)
        if "measurements" in data:
            merged = dict(record.get("measurements") or {})
            incoming = data["measurements"] if isinstance(data["measurements"], dict) else {}
            for key, value in incoming.items():
                if value is None or str(value).strip() == "":
                    merged.pop(key, None)
                else:
                    merged[key] = value
            fields["measurements"] = checklist.clean_measurements(definition, merged)
        if "note" in data:
            fields["note"] = str(data.get("note") or "").strip()[:1000]
        saved = datastore.save_inspection_checklist(team["number"], event_id=event_id, **fields)
        return jsonify(_payload(team, saved, definition))

    @bp.post("/inspection-checklist/<team_number>/finish")
    @require_login
    @inspector_only
    def checklist_finish(team_number):
        """Teftişi bitirir. Sonucu sunucu belirler: bütün maddeler uygunsa GEÇTİ, değilse GEÇMEDİ."""
        event_id, definition, error = _context()
        if error:
            return error
        team = _team(team_number)
        if not team:
            return jsonify({"error": "Takım bulunamadı"}), 404
        record = datastore.get_inspection_checklist(team["number"], event_id=event_id)
        if not record:
            return jsonify({"error": "Teftişe başlanmamış"}), 400
        if record.get("result") in (checklist.RESULT_PASSED, checklist.RESULT_FAILED):
            return jsonify({"error": "Teftiş zaten bitirilmiş"}), 409
        ev = checklist.evaluate(definition, record.get("items"), record.get("measurements"))
        if ev["unanswered"]:
            return jsonify({"error": "İşaretlenmemiş madde var: " + ", ".join(ev["unanswered"]), "evaluation": ev}), 400
        if ev["conflicts"]:
            return jsonify({
                "error": "Ölçümü sınır dışı olan madde \"E\" işaretli: " + ", ".join(ev["conflicts"])
                         + ". Maddeyi \"H\" yapın ya da ölçümü düzeltin.",
                "evaluation": ev,
            }), 400
        result = checklist.RESULT_PASSED if ev["can_pass"] else checklist.RESULT_FAILED
        user = session.get("user", "?")
        history = list(record.get("history") or [])
        history.append(datastore.inspection_history_entry(record, result, ev["failed_items"], user))
        saved = datastore.save_inspection_checklist(
            team["number"], event_id=event_id,
            result=result, history=history, inspector=user,
            finished_at=datetime.now().isoformat(timespec="seconds"),
            approved_by=None, approved_at=None,
        )
        logger.info("Teftiş bitti: takım=%s sonuç=%s müfettiş=%s", team["number"], result, user)
        return jsonify(_payload(team, saved, definition))

    @bp.post("/inspection-checklist/<team_number>/reopen")
    @require_login
    @inspector_only
    def checklist_reopen(team_number):
        """Yeniden teftiş: işaretler korunur, sonuç ve onay kalkar, teftiş sayısı artar."""
        event_id, definition, error = _context()
        if error:
            return error
        team = _team(team_number)
        if not team:
            return jsonify({"error": "Takım bulunamadı"}), 404
        record = datastore.get_inspection_checklist(team["number"], event_id=event_id)
        if not record or record.get("result") not in (checklist.RESULT_PASSED, checklist.RESULT_FAILED):
            return jsonify({"error": "Yeniden teftiş yalnızca bitirilmiş teftişte başlatılır"}), 400
        saved = datastore.save_inspection_checklist(
            team["number"], event_id=event_id,
            result=checklist.RESULT_IN_PROGRESS, attempt=(record.get("attempt") or 1) + 1,
            finished_at=None, approved_by=None, approved_at=None, inspector=session.get("user", "?"),
        )
        return jsonify(_payload(team, saved, definition))

    @bp.post("/inspection-checklist/<team_number>/approve")
    @require_login
    @head_only
    def checklist_approve(team_number):
        """Baş Robot Müfettişi onayı. Body: {"approved": false} onayı kaldırır."""
        event_id, definition, error = _context()
        if error:
            return error
        team = _team(team_number)
        if not team:
            return jsonify({"error": "Takım bulunamadı"}), 404
        record = datastore.get_inspection_checklist(team["number"], event_id=event_id)
        data = request.get_json(silent=True) or {}
        approve = data.get("approved", True) is not False
        if approve and (not record or record.get("result") != checklist.RESULT_PASSED):
            return jsonify({"error": "Yalnızca GEÇTİ sonuçlu teftiş onaylanabilir"}), 400
        if not record:
            return jsonify({"error": "Teftiş kaydı yok"}), 400
        saved = datastore.save_inspection_checklist(
            team["number"], event_id=event_id,
            approved_by=session.get("user", "?") if approve else None,
            approved_at=datetime.now().isoformat(timespec="seconds") if approve else None,
        )
        return jsonify(_payload(team, saved, definition))


def register_inspection_checklist_page(app, datastore, require_login, require_roles):
    """Tablet sayfası: /inspection-checklist (müfettiş ve baş müfettiş)."""

    @app.get("/inspection-checklist")
    @require_login
    @require_roles("mufettis", "bas_mufettis")
    def inspection_checklist_page():
        role = (datastore.get_user_role(session.get("user")) or "").lower()
        can_approve = role == "admin" or "bas_mufettis" in role or "etkinlik_yoneticisi" in role
        return render_template(
            "inspection_checklist.html",
            checklist_available=bool(get_definition(datastore)),
            can_approve=can_approve,
        )
