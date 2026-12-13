"""
Ödül şablonları ve ödül kuralları (oyun paketlerinin ortak yardımcıları).

Şablon satırı: {name, category, type, sponsor, icon, description, auto?}
    type   "Jüri" | "Performans" | "Özel" | "Diğer"   (Ödül Yönetimi'ndeki tür listesi)
    auto   ödülün saha verisinden nasıl beslendiği (yoksa jüri kararı):
           "playoff_champion" / "playoff_finalist"  play-off bitince kendiliğinden yazılır
           "auto_average"                            aday listesi önerilir, karar jüride

İttifak ödüllerinin adları routes/match_control.py PLAYOFF_AWARD_LABELS ile birebir
aynı olmalıdır (tests/test_award_templates.py bunu denetler).
"""

from __future__ import annotations

from typing import Any, Dict, List

JURY_TYPE = "Jüri"
JURY_CATEGORY = "Jüri Değerlendirmeli"
PERFORMANCE_CATEGORY = "Robot Performansı"

PLAYOFF_CHAMPION_AWARDS = [
    "Robot Performansı Kazanan İttifak (1)",
    "Robot Performansı Kazanan İttifak (2)",
]
PLAYOFF_FINALIST_AWARDS = [
    "Robot Performansı Finalist İttifak (1)",
    "Robot Performansı Finalist İttifak (2)",
]


def jury_award(name: str, icon: str, description: str) -> Dict[str, Any]:
    return {
        "name": name, "category": JURY_CATEGORY, "type": JURY_TYPE,
        "sponsor": "", "icon": icon, "description": description,
    }


def performance_award(name: str, icon: str, description: str, auto: str = "") -> Dict[str, Any]:
    award = {
        "name": name, "category": PERFORMANCE_CATEGORY, "type": "Performans",
        "sponsor": "", "icon": icon, "description": description,
    }
    if auto:
        award["auto"] = auto
    return award


def alliance_awards() -> List[Dict[str, Any]]:
    """Play-off sonucundan kendiliğinden yazılan dört ittifak ödülü."""
    note = "Playoff bitince otomatik atanır; Ödül Atama'dan düzenlenebilir."
    out = []
    for i, name in enumerate(PLAYOFF_CHAMPION_AWARDS, start=1):
        out.append(performance_award(
            name, "🥇",
            f"Playoff (çift eleme) büyük finalini kazanan ittifağın {i}. takımına verilir. {note}",
            auto="playoff_champion",
        ))
    for i, name in enumerate(PLAYOFF_FINALIST_AWARDS, start=1):
        out.append(performance_award(
            name, "🥈",
            f"Playoff büyük finalinde finalist (ikinci) olan ittifağın {i}. takımına verilir. {note}",
            auto="playoff_finalist",
        ))
    return out


def jury_award_conflicts(awards: List[Dict[str, Any]], winners: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Birden fazla jüri ödülüne atanmış takımlar.

    awards:  etkinliğin ödül listesi (tür bilgisi buradan gelir)
    winners: [{award_name, winner_team_number}]
    Döner:   [{"team": "202701", "awards": ["Kalite Ödülü", "Kontrol Ödülü"]}]
    """
    jury_names = {
        str(a.get("name") or "").strip()
        for a in awards or []
        if str(a.get("type") or "").strip() == JURY_TYPE
    }
    by_team: Dict[str, List[str]] = {}
    for w in winners or []:
        team = str(w.get("winner_team_number") or "").strip()
        name = str(w.get("award_name") or "").strip()
        if team and name in jury_names and name not in by_team.setdefault(team, []):
            by_team[team].append(name)
    return [
        {"team": team, "awards": names}
        for team, names in sorted(by_team.items())
        if len(names) > 1
    ]
