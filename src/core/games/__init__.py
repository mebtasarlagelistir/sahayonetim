"""
Oyun kaydı.

Etkinliğin oyunu events.data["game"] alanında tutulur. Bu alanı olmayan
(eski) etkinlikler 2025-2026 İstanbul ve Su sayılır; veri göçü gerekmez.

Kullanım:
    from src.core.games import get_game_for_event
    game = get_game_for_event(datastore, event_id)
    scores = game.calculate_match(scoring_data)
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .base import GameDefinition
from .geri_donustur import GeriDonusturGame
from .istanbul_su import IstanbulSuGame

logger = logging.getLogger(__name__)

# Oyun alanı olmayan eski etkinliklerin oyunu
LEGACY_GAME_ID = IstanbulSuGame.id
# Yeni turnuva açılırken önerilen oyun (en güncel sezon)
CURRENT_GAME_ID = GeriDonusturGame.id

_GAMES: Dict[str, GameDefinition] = {
    g.id: g for g in (IstanbulSuGame(), GeriDonusturGame())
}


def list_games() -> List[Dict[str, Any]]:
    """Oyunlar, en yeni sezon önce."""
    games = sorted(_GAMES.values(), key=lambda g: g.season, reverse=True)
    return [{**g.info(), "current": g.id == CURRENT_GAME_ID} for g in games]


def is_known_game(game_id: Optional[str]) -> bool:
    return bool(game_id) and game_id in _GAMES


def get_game(game_id: Optional[str]) -> GameDefinition:
    if game_id and game_id in _GAMES:
        return _GAMES[game_id]
    if game_id:
        logger.warning("Bilinmeyen oyun %r; %s kullanılıyor", game_id, LEGACY_GAME_ID)
    return _GAMES[LEGACY_GAME_ID]


def game_id_from_event_data(event_data: Optional[Dict[str, Any]]) -> str:
    game_id = (event_data or {}).get("game")
    return game_id if is_known_game(game_id) else LEGACY_GAME_ID


def get_game_for_event(datastore, event_id: Optional[int] = None) -> GameDefinition:
    """Etkinliğin oyunu; event_id verilmezse aktif etkinlik."""
    try:
        return get_game(datastore.get_event_game_id(event_id))
    except Exception as exc:  # veritabanı okunamazsa eski davranış
        logger.warning("Etkinlik oyunu okunamadı (event_id=%s): %s", event_id, exc)
        return get_game(LEGACY_GAME_ID)


def rank_event_teams(datastore, event_id, qualification_matches, mode: str = "current"):
    """
    Etkinliğin oyununa göre takım sıralaması. Eksik SP kayıtlarını tamamlar;
    oyun eşitliği kurayla bozuyorsa kayıtlı kura sonuçlarını kullanır
    (events.data["ranking_lottery"]).
    """
    game = get_game_for_event(datastore, event_id)
    game.ensure_ranking_points(qualification_matches)
    lottery = None
    if game.uses_lottery:
        try:
            data = datastore.get_event_data(event_id) if event_id is not None else datastore.get_event()
            lottery = (data or {}).get("ranking_lottery") or {}
        except Exception as exc:
            logger.warning("Kura sonuçları okunamadı (event_id=%s): %s", event_id, exc)
    return game.rank_teams(qualification_matches, mode=mode, lottery=lottery)


def draw_ranking_lottery(datastore, event_id, qualification_matches, rng=None):
    """
    Kura gerektiren eşitlikler için kura çeker ve sonucu etkinlik verisine yazar.

    Daha önce çekilmiş kura değişmez: yalnızca kurası olmayan takımlara, grubundaki
    mevcut değerlerle çakışmayan bir sayı verilir (büyük sayı üst sırada).
    Döner: {"drawn": {takım: sayı}, "groups": [[takım, ...], ...], "lottery": {...}}
    """
    import random
    from datetime import datetime

    rng = rng or random.SystemRandom()
    game = get_game_for_event(datastore, event_id)
    if not game.uses_lottery:
        return {"drawn": {}, "groups": [], "lottery": {}}

    data = datastore.get_event_data(event_id) or {}
    lottery = {str(k): int(v) for k, v in (data.get("ranking_lottery") or {}).items()}
    ranked = rank_event_teams(datastore, event_id, qualification_matches)
    groups = game.lottery_groups(ranked)
    drawn = {}
    for teams in groups:
        missing = [t for t in teams if t not in lottery]
        if not missing:
            continue
        used = {lottery[t] for t in teams if t in lottery}
        pool = [n for n in range(1, 1000) if n not in used]
        for team, number in zip(missing, rng.sample(pool, len(missing))):
            lottery[team] = number
            drawn[team] = number
    if drawn:
        log = list(data.get("ranking_lottery_log") or [])
        log.append({"at": datetime.now().isoformat(timespec="seconds"), "drawn": drawn})
        datastore.update_event_data(event_id, {"ranking_lottery": lottery, "ranking_lottery_log": log})
    return {"drawn": drawn, "groups": groups, "lottery": lottery}


__all__ = [
    "GameDefinition",
    "LEGACY_GAME_ID",
    "CURRENT_GAME_ID",
    "list_games",
    "is_known_game",
    "get_game",
    "game_id_from_event_data",
    "get_game_for_event",
    "rank_event_teams",
    "draw_ranking_lottery",
]
