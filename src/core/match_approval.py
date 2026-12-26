"""
Baş Hakem onayı: resmi maçın sonucu ne zaman kesinleşir, ne zaman seyirciye gösterilebilir.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Optional, Tuple

from src.core.games import get_game_for_event
from src.core.scoring.realtime import get_realtime_manager


def _stored_scoring(match_info: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    stored = (match_info or {}).get("scoring_data")
    return stored if isinstance(stored, dict) else {}


def approval_required(datastore, event_id, match_source) -> bool:
    """Onay yalnız resmi maçlarda ve oyun tanımı istiyorsa gerekir."""
    game = get_game_for_event(datastore, event_id)
    return match_source != "practice" and bool(getattr(game, "requires_head_approval", False))


def head_approval_state(datastore, event_id, match_info, match_source, match_key) -> Tuple[bool, bool, Dict[str, Any]]:
    """Baş Hakem onayı durumu: (gerekli mi, onaylandı mı, hakem meta verisi)."""
    required = approval_required(datastore, event_id, match_source)
    meta = dict(_stored_scoring(match_info).get("referee_meta") or {})
    live = get_realtime_manager().get_current_scores(match_key) or {}
    if isinstance(live.get("referee_meta"), dict):
        meta.update(live["referee_meta"])
    head = meta.get("head") if isinstance(meta.get("head"), dict) else {}
    return required, head.get("approved") is True, meta


def results_block_reason(datastore, event_id, match_id, match_source, results, scoring_data=None) -> Optional[str]:
    """
    Maç sonucu seyirci ekranına gönderilebilir mi? Engel yoksa None, varsa kullanıcıya gösterilecek metin.

    Baş Hakem onayı isteyen oyunda resmi maçın sonucu iki koşulla gösterilir:
    - Maç onaylanmış ya da tamamlanmış olmalı (onaysız tamamlama zaten gerekçe ister).
    - Gönderilen puan sunucudaki kayıtla aynı olmalı; Maç Kontrol ekranı bağlantı kopması
      yüzünden geride kalmışsa eski puan sonuç diye gösterilmez. Yalnız toplama bakmak yetmez:
      toplam aynı kalırken eşitlik kuralının kazananı, SP ya da kart değişebilir.
    """
    if not approval_required(datastore, event_id, match_source):
        return None

    match = next((m for m in datastore.get_match_schedule(event_id=event_id)
                  if str(m["id"]) == str(match_id)), None)
    if match is None:
        return "Sonucun hangi maça ait olduğu belirlenemedi. Sayfayı yenileyip yeniden deneyin."

    match_key = f"{event_id}_{match_source}_{match['id']}"
    completed = match.get("status") == "completed"
    _required, approved, meta = head_approval_state(datastore, event_id, match, match_source, match_key)
    if not completed and not approved:
        waiting = [f"{label} hakem girişini bitirmedi" for side, label in (("red", "kırmızı"), ("blue", "mavi"))
                   if not (meta.get(side) or {}).get("submitted")]
        return ("Baş Hakem bu maçı henüz onaylamadı" + (f" ({', '.join(waiting)})" if waiting else "")
                + ". Sonuç, onaydan sonra seyirciye gösterilir.")

    game = get_game_for_event(datastore, event_id)
    stored = _stored_scoring(match)
    live = {} if completed else (get_realtime_manager().get_current_scores(match_key) or {})
    saved = {side: game.scoring_inputs(live.get(side) or stored.get(side)) for side in ("red", "blue")}
    calc = game.calculate_match(saved)
    totals = {side: match.get(f"{side}_score") or 0 if completed else calc[side].get("total_score", 0)
              for side in ("red", "blue")}
    results = results if isinstance(results, dict) else {}
    differs = any(results.get(f"{side}_score") != totals[side] for side in ("red", "blue"))
    if not differs and isinstance(scoring_data, dict):
        differs = any(game.scoring_inputs(scoring_data.get(side)) != saved[side] for side in ("red", "blue"))
    if differs:
        score = f"Kırmızı {totals['red']} - Mavi {totals['blue']}"
        if completed:
            return (f"Formdaki puan kayıtlı sonuçtan farklı ({score}). Puanı siz değiştirdiyseniz önce kaydedin; "
                    "değiştirmediyseniz maçı listeden yeniden seçin.")
        return f"Bu ekrandaki puan onaylanan puandan farklı ({score}). Sayfayı yenileyip yeniden deneyin."
    return None


def withdraw_approval_if_changed(datastore, event_id, match_info, match_source, match_key,
                                 alliance, scoring_data) -> Optional[Dict[str, Any]]:
    """
    Onaylanan puan Maç Kontrol'den değiştirilirse Baş Hakem onayı düşer (tabletten düzeltmede olduğu gibi).
    Puan aynıysa onay kalır: Maç Kontrol her kayıtta iki ittifakı birden gönderir.
    Canlı kayıt güncellenmeden ÖNCE çağrılır. Onay düştüyse yeni hakem meta verisi, düşmediyse None döner.
    """
    required, approved, meta = head_approval_state(datastore, event_id, match_info, match_source, match_key)
    if not (required and approved):
        return None
    game = get_game_for_event(datastore, event_id)
    manager = get_realtime_manager()
    live = manager.get_current_scores(match_key) or {}
    before = live.get(alliance) or _stored_scoring(match_info).get(alliance)
    if game.scoring_inputs(scoring_data) == game.scoring_inputs(before):
        return None
    now = datetime.now().isoformat()
    meta["head"] = {
        **meta["head"],
        "approved": False,
        "invalidated_at": now,
        "invalidated_reason": f"{alliance} skoru onaydan sonra Maç Kontrol'den değiştirildi",
        "last_updated": now,
    }
    manager.update_referee_meta(match_key, meta)
    return meta
