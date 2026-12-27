"""
2026-2027 sezonu: Geri Dönüştür.

Kaynak: GERİ DÖNÜŞTÜR OYUN KILAVUZU (12.12.2026 metni), bölüm 2.4.1.3 puan
tabloları, 2.4.1.2 cezalar ve kartlar, 5.1 sıralama, 5.2 play-off.

Puan değerleri yalnızca RULES içinde tutulur. Kılavuzda açık kalan noktalar
OPEN_QUESTIONS içinde; komite kararı gelince yalnızca o satır değişir.

Puan verisi (ittifak başına, hakem tabletinden):
    auto_leave_r1/r2, auto_park_r1/r2, auto_controller_touch_r1/r2   bool
    auto_gdt                       OKS'de GDT'ye ulaşan kendi şişesi
    auto_touch_gdt                 kumandasına dokunulan robotun OKS'de GDT'ye ulaştırdığı
                                   şişe (auto_gdt'ye yazılmaz; SKS şişesi sayılır)
    teleop_gdt                     SKS'de GDT'ye ulaşan kendi şişesi
    atm_bottles                    maç sonunda ATM'deki kendi şişesi
    pota_balls                     potadaki top
    teleop_park_r1/r2              bool
    opp_color_bottles              bu ittifakın GDT/ATM'sindeki rakip renkli şişe
                                   (şişenin sahibine +1, ceza değildir)
    pen_auto_early_ball, pen_auto_midline, pen_field_exit,
    pen_protected_zone, yellow_card, pen_human, pen_opp_atm
                                   bu ittifakın yaptığı ihlaller (karşıya puan)
    red_card_r1/r2                 bool (o takım 0 SP; ittifak skoru korunur)
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Optional

from .awards import alliance_awards, jury_award, performance_award
from .base import GameDefinition, as_dict, as_list, to_int

AUTONOMOUS_AWARD = "Otonom Mod Ödülü"
JURY_SPECIAL_AWARD = "Jüri Özel Ödülü"
# Otonom Mod önerisinde gösterilen aday sayısı (son sıradaki eşitlik listeye dâhil edilir)
AUTONOMOUS_AWARD_CANDIDATES = 5

ROBOTS = (1, 2)

RULES: Dict[str, Any] = {
    "auto": {"leave": 4, "park": 4, "gdt": 4},
    "teleop": {"gdt": 2, "atm": 1, "pota": 10, "park": 4},
    "wrong_bottle_to_owner": 1,
    "bottles_per_ball": 5,
    "max_balls": 8,
    "max_bottles": 40,
    # Bu ittifakın ihlali → karşı ittifaka puan
    "penalties": {
        # Kılavuz bu ihlali sarı kart ihlalleri arasında da sayar; ceza tektir (+5).
        "pen_auto_early_ball": {"points": 5, "label": "Erken top sürme (OKS)",
                                "hint": "Yalnız buraya yazılır; sarı kart sayacına ayrıca yazılmaz"},
        "pen_auto_midline": {"points": 5, "label": "Orta çizgi ihlali (OKS)", "max": 2},
        "pen_field_exit": {"points": 5, "label": "Saha dışına parça çıkarma"},
        "pen_protected_zone": {"points": 5, "label": "Korunan bölge (5 sn'yi aşan her 5 sn)"},
        "yellow_card": {"points": 5, "label": "Sarı kart ihlali"},
        "pen_human": {"points": 5, "label": "Sürücü / insan oyuncu ihlali"},
        "pen_opp_atm": {"points": 10, "label": "Rakip ATM'ye müdahale"},
    },
    "sp": {
        "win": 2,
        "tie": 1,
        "auto_bonus": 1,          # OKS'de GDT'ye en az auto_bonus_min şişe
        "auto_bonus_min": 5,
        "bottle_bonus_every": 20,  # maç boyunca her 20 GDT şişesi +1 SP
        "max_per_match": 5,
    },
}

OPEN_QUESTIONS: Dict[str, Any] = {
    # Kılavuz tablosu: "top hakkı ayrıca verilmez"; hakem belgeleri: "+1 SP + 1 top".
    "auto_bonus_gives_ball": False,
}

ZERO_SP_STATUSES = {"dq": "Diskalifiye", "ry": "Robot yok"}
# Robotu sahada oynamayan durumlar. Bypass'ta takım maça katılmış sayılır ve SP alır, ama robotu
# oynamadığı için o maç Otonom Mod Ödülü ortalamasına girmez.
ROBOT_ABSENT_STATUSES = {"dq", "ry", "bypass"}

COUNTER_LIMITS = {
    "auto_gdt": RULES["max_bottles"],
    "auto_touch_gdt": RULES["max_bottles"],
    "teleop_gdt": RULES["max_bottles"],
    "atm_bottles": RULES["max_bottles"],
    "opp_color_bottles": RULES["max_bottles"],
    "pota_balls": RULES["max_balls"],
    "pen_auto_midline": 2,
}

BOOL_PREFIXES = ("auto_leave", "auto_park", "auto_controller_touch", "teleop_park", "red_card")


def _flag(data: Dict[str, Any], key: str) -> bool:
    v = data.get(key)
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "on", "yes", "evet")
    return bool(v)


class GeriDonusturGame(GameDefinition):
    id = "geri_donustur_2026"
    name = "Geri Dönüştür"
    season = "2026-2027"
    description = "Pet şişe geri dönüşümü, ATM ve pota; 2 robotlu ittifaklar"

    timings = {
        "autonomous": 30,
        "transition": 10,
        "driver": 120,
        "endgame_warning": 0,
        "post_match": 10,
    }

    sp_columns = [
        {"id": "result", "label": "SP Sonuç", "short": "S"},
        {"id": "auto_bonus", "label": "SP OKS Bonusu", "short": "O"},
        {"id": "bottle_bonus", "label": "SP Şişe Bonusu", "short": "Ş"},
    ]

    uses_lottery = True
    server_authoritative = True
    requires_head_approval = True  # hakem belgeleri: skor Baş Hakem onayından sonra yayımlanır
    no_show_is_surrogate = False  # kılavuz 4.1.2: maça çıkmayan takım 0 SP alır
    single_elimination_playoff = False  # final maçları 6 ittifak çift eleme (M1–M11)

    # ------------------------------------------------------------- yardımcılar
    def _norm(self, data: Any) -> Dict[str, Any]:
        d = as_dict(data)
        out: Dict[str, Any] = {}
        for i in ROBOTS:
            for p in BOOL_PREFIXES:
                out[f"{p}_r{i}"] = _flag(d, f"{p}_r{i}")
        for key in ("auto_gdt", "auto_touch_gdt", "teleop_gdt", "atm_bottles", "pota_balls", "opp_color_bottles"):
            out[key] = max(0, to_int(d.get(key)))
        for key in RULES["penalties"]:
            out[key] = max(0, to_int(d.get(key)))
        return out

    def scoring_inputs(self, scoring_data: Any) -> Dict[str, Any]:
        return self._norm(self.sanitize(as_dict(scoring_data)))

    @staticmethod
    def _total_gdt(d: Dict[str, Any]) -> int:
        """Maç boyunca GDT'ye ulaşan şişe: top hakkı ve 20 şişe bonusu bu sayıya göre verilir."""
        return d["auto_gdt"] + d["auto_touch_gdt"] + d["teleop_gdt"]

    @staticmethod
    def ball_allowance(total_gdt: int, auto_gdt: int = 0) -> int:
        balls = total_gdt // RULES["bottles_per_ball"]
        if OPEN_QUESTIONS["auto_bonus_gives_ball"] and auto_gdt >= RULES["sp"]["auto_bonus_min"]:
            balls += 1
        return min(balls, RULES["max_balls"])

    # ------------------------------------------------------------------ şema
    def scoring_schema(self) -> Dict[str, Any]:
        a, t = RULES["auto"], RULES["teleop"]
        pen = RULES["penalties"]
        return {
            "robots_per_alliance": len(ROBOTS),
            "sections": [
                {
                    "id": "auto",
                    "title": "OKS – Otonom (30 sn)",
                    "css": "auto-section",
                    "groups": [
                        {"title": "Robotlar", "fields": [
                            {"key": "auto_leave", "type": "per_robot", "label": "Alandan ayrılma", "points": a["leave"]},
                            {"key": "auto_park", "type": "per_robot", "label": "Otonom park", "points": a["park"],
                             "hint": "Önce alandan ayrılmış olmalı"},
                            {"key": "auto_controller_touch", "type": "per_robot", "label": "Kumandaya dokundu",
                             "hint": "Ayrılma ve park puanı kendiliğinden silinir; bu robotun OKS şişelerini "
                                     "aşağıdaki ihlalli şişe sayacına yazın", "warn": True},
                        ]},
                        {"title": "Geri dönüşüm", "fields": [
                            {"key": "auto_gdt", "type": "counter", "label": "GDT'ye ulaşan şişe", "points": a["gdt"],
                             "max": RULES["max_bottles"], "hint": "OKS bitiş sinyalinde sayılır"},
                            {"key": "auto_touch_gdt", "type": "counter", "label": "Kumandaya dokunan robotun OKS şişesi",
                             "points": t["gdt"], "max": RULES["max_bottles"], "warn": True,
                             "hint": "Üstteki sayaca yazılmaz. SKS şişesi sayılır: top hakkına ve 20 şişe "
                                     "bonusuna eklenir, OKS'de 5 şişe bonusuna eklenmez"},
                        ]},
                    ],
                },
                {
                    "id": "teleop",
                    "title": "SKS – Sürücü kontrollü (120 sn)",
                    "css": "teleop-section",
                    "groups": [
                        {"title": "Geri dönüşüm", "fields": [
                            {"key": "teleop_gdt", "type": "counter", "label": "GDT'ye ulaşan şişe", "points": t["gdt"],
                             "max": RULES["max_bottles"]},
                            {"key": "atm_bottles", "type": "counter", "label": "ATM'deki şişe (maç sonu)", "points": t["atm"],
                             "max": RULES["max_bottles"]},
                            {"key": "opp_color_bottles", "type": "counter", "label": "Rakip renkli şişe (bizim GDT/ATM)",
                             "points": RULES["wrong_bottle_to_owner"], "to_opponent": True, "max": RULES["max_bottles"],
                             "hint": "Şişenin sahibine +1; ceza değildir"},
                        ]},
                        {"title": "İleri dönüşüm", "fields": [
                            {"key": "pota_balls", "type": "counter", "label": "Potadaki top", "points": t["pota"],
                             "max": RULES["max_balls"], "limit_by": "ball_allowance",
                             "hint": "Top hakkını aşan topun puanı sayılmaz"},
                            {"key": "ball_allowance", "type": "computed", "label": "Top hakkı",
                             "hint": f"Maç boyunca her {RULES['bottles_per_ball']} GDT şişesi = 1 top",
                             "formula": self._ball_formula()},
                        ]},
                        {"title": "Maç sonu", "fields": [
                            {"key": "teleop_park", "type": "per_robot", "label": "Park", "points": t["park"]},
                        ]},
                    ],
                },
                {
                    "id": "penalties",
                    "title": "İhlaller (karşı ittifaka yazılır)",
                    "css": "penalty-section",
                    "groups": [
                        {"title": "Cezalar", "fields": [
                            {"key": key, "type": "counter", "label": rule["label"], "points": rule["points"],
                             "to_opponent": True, **({"max": rule["max"]} if "max" in rule else {}),
                             **({"hint": rule["hint"]} if "hint" in rule else {})}
                            for key, rule in pen.items()
                        ]},
                        {"title": "Kırmızı kart", "fields": [
                            {"key": "red_card", "type": "per_robot", "label": "Kırmızı kart",
                             "hint": "Takım bu maçta 0 SP alır; ittifak skoru korunur", "warn": True},
                        ]},
                    ],
                },
            ],
        }

    @staticmethod
    def _ball_formula() -> Dict[str, Any]:
        """Top hakkının tablette anında gösterilmesi için bildirimsel formül (ball_allowance ile aynı)."""
        formula: Dict[str, Any] = {
            "sum": ["auto_gdt", "auto_touch_gdt", "teleop_gdt"],
            "div": RULES["bottles_per_ball"],
            "max": RULES["max_balls"],
        }
        if OPEN_QUESTIONS["auto_bonus_gives_ball"]:
            formula["bonus_if"] = {"field": "auto_gdt", "gte": RULES["sp"]["auto_bonus_min"], "add": 1}
        return formula

    def breakdown_labels(self) -> Dict[str, Dict[str, str]]:
        return {
            "autonomous": {"leave": "Alandan ayrılma", "park": "Otonom park", "gdt": "GDT şişesi"},
            "teleop": {"gdt": "GDT şişesi", "touch_gdt": "Kumanda ihlalli OKS şişesi", "atm": "ATM şişesi",
                       "pota": "Potadaki top", "park": "Park"},
            "penalties": {key: rule["label"] for key, rule in RULES["penalties"].items()},
        }

    def frontend_constants(self) -> Dict[str, Any]:
        return {
            "GAME_ID": self.id,
            "RULES": RULES,
            "OPEN_QUESTIONS": OPEN_QUESTIONS,
        }

    # -------------------------------------------------------------- doğrulama
    def sanitize(self, scoring_data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(scoring_data, dict):
            return scoring_data
        out = dict(scoring_data)
        for key, value in scoring_data.items():
            if key.startswith(BOOL_PREFIXES):
                out[key] = _flag(scoring_data, key)
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                continue
            if key in COUNTER_LIMITS or key in RULES["penalties"]:
                v = max(0, to_int(value))
                limit = COUNTER_LIMITS.get(key) or RULES["penalties"].get(key, {}).get("max")
                if limit is not None:
                    v = min(v, limit)
                out[key] = v
            elif isinstance(value, (int, float)) and value < 0:
                out[key] = 0
        return out

    def validate(self, scoring_data: Dict[str, Any]) -> List[str]:
        d = self._norm(scoring_data)
        warnings = []
        total_gdt = self._total_gdt(d)
        if total_gdt > RULES["max_bottles"]:
            warnings.append(f"GDT şişesi toplamı {total_gdt}; bir ittifakın en fazla {RULES['max_bottles']} şişesi var.")
        allowance = self.ball_allowance(total_gdt, d["auto_gdt"])
        if d["pota_balls"] > allowance:
            excess = d["pota_balls"] - allowance
            warnings.append(
                f"Potada {d['pota_balls']} top var, top hakkı {allowance}. Hakkı aşan {excess} topun pota puanı "
                f"sayılmadı. Hatalı top besleme cezasını (sarı kart ihlali, +5) ayrıca işaretleyin."
            )
        if d["auto_touch_gdt"] and not any(d[f"auto_controller_touch_r{i}"] for i in ROBOTS):
            warnings.append("Kumandaya dokunan robotun OKS şişesi girilmiş ama hiçbir robotta "
                            "\"Kumandaya dokundu\" işaretli değil.")
        for i in ROBOTS:
            if d[f"auto_park_r{i}"] and not d[f"auto_leave_r{i}"]:
                warnings.append(f"R{i} otonom park işaretli ama alandan ayrılma işaretli değil; park puanı verilmez.")
        return warnings

    # ------------------------------------------------------------------ puan
    def calculate_alliance(self, alliance: str, own: Dict[str, Any], opponent: Dict[str, Any]) -> Dict[str, Any]:
        o = self._norm(own)
        p = self._norm(opponent)
        a, t = RULES["auto"], RULES["teleop"]

        leave_robots = park_robots = 0
        for i in ROBOTS:
            if o[f"auto_controller_touch_r{i}"]:
                continue
            if o[f"auto_leave_r{i}"]:
                leave_robots += 1
                if o[f"auto_park_r{i}"]:
                    park_robots += 1

        auto = {
            "leave": leave_robots * a["leave"],
            "park": park_robots * a["park"],
            "gdt": o["auto_gdt"] * a["gdt"],
        }
        # Kılavuz 2.4.1.2: hatalı sokulan topla kazanılan pota puanı sayılmaz. Potadaki
        # toplardan yalnızca top hakkı kadarı puan getirir (girilen sayı olduğu gibi saklanır).
        total_gdt = self._total_gdt(o)
        allowance = self.ball_allowance(total_gdt, o["auto_gdt"])
        pota_counted = min(o["pota_balls"], allowance)
        teleop = {
            "gdt": o["teleop_gdt"] * t["gdt"],
            # Kılavuz 2.4.1.1: kumandasına dokunulan robotun OKS şişeleri SKS şişesi sayılır;
            # OKS puanına ve OKS'deki 5 şişe bonusuna girmez.
            "touch_gdt": o["auto_touch_gdt"] * t["gdt"],
            "atm": o["atm_bottles"] * t["atm"],
            "pota": pota_counted * t["pota"],
            "park": sum(1 for i in ROBOTS if o[f"teleop_park_r{i}"]) * t["park"],
        }
        penalties_given = {k: o[k] * r["points"] for k, r in RULES["penalties"].items()}
        received_from_penalties = sum(p[k] * r["points"] for k, r in RULES["penalties"].items())
        received_from_opponent = p["opp_color_bottles"] * RULES["wrong_bottle_to_owner"]

        auto_total = sum(auto.values())
        teleop_total = sum(teleop.values())
        total = auto_total + teleop_total + received_from_penalties + received_from_opponent

        return {
            "autonomous_total": auto_total,
            "teleop_total": teleop_total,
            "penalty_total": sum(penalties_given.values()),
            "received_from_penalties": received_from_penalties,
            "received_from_opponent_actions": received_from_opponent,
            "total_score": total,
            "disqualified": False,
            "breakdown": {
                "autonomous": auto,
                "teleop": teleop,
                "penalties": penalties_given,
            },
            "extras": {
                "total_gdt": total_gdt,
                "ball_allowance": allowance,
                "pota_balls_counted": pota_counted,
                "pota_balls_excess": o["pota_balls"] - pota_counted,
                "pota_points": teleop["pota"],
                "score_without_penalties": total - received_from_penalties,
                "red_cards": [i for i in ROBOTS if o[f"red_card_r{i}"]],
                "warnings": self.validate(own),
            },
        }

    # -------------------------------------------------------------------- SP
    def _alliance_bonus(self, data: Dict[str, Any]) -> Dict[str, int]:
        d = self._norm(data)
        sp = RULES["sp"]
        return {
            "auto_bonus": sp["auto_bonus"] if d["auto_gdt"] >= sp["auto_bonus_min"] else 0,
            "bottle_bonus": self._total_gdt(d) // sp["bottle_bonus_every"],
        }

    def calculate_ranking_points(self, match_type, red_score, blue_score, scoring_data, red_alliance, blue_alliance):
        sd = as_dict(scoring_data)
        empty = {"result": 0, "auto_bonus": 0, "bottle_bonus": 0, "total": 0}
        out: Dict[str, Any] = {"game": self.id, "red": dict(empty), "blue": dict(empty), "teams": {}}
        alliances = {"red": as_list(red_alliance), "blue": as_list(blue_alliance)}
        if match_type == "practice":
            for side, teams in alliances.items():
                for team in teams:
                    out["teams"][str(team)] = dict(empty)
            return out

        sp = RULES["sp"]
        red_score, blue_score = to_int(red_score), to_int(blue_score)
        result = {"red": 0, "blue": 0}
        if red_score > blue_score:
            result["red"] = sp["win"]
        elif blue_score > red_score:
            result["blue"] = sp["win"]
        else:
            result["red"] = result["blue"] = sp["tie"]

        statuses = as_dict(sd.get("team_statuses"))
        for side in ("red", "blue"):
            data = self._norm(sd.get(side))
            bonus = self._alliance_bonus(sd.get(side))
            base = {"result": result[side], **bonus}
            base["total"] = min(sp["max_per_match"], sum(base.values()))
            out[side] = base
            side_status = as_dict(statuses.get(side))
            for idx, team in enumerate(alliances[side], start=1):
                reason = None
                if data.get(f"red_card_r{idx}"):
                    reason = "Kırmızı kart"
                elif str(side_status.get(f"r{idx}") or "") in ZERO_SP_STATUSES:
                    reason = ZERO_SP_STATUSES[str(side_status.get(f"r{idx}"))]
                if reason:
                    out["teams"][str(team)] = {**empty, "zero_reason": reason}
                else:
                    out["teams"][str(team)] = dict(base)
        return out

    def normalize_ranking_points(self, rp: Any) -> Dict[str, Any]:
        return as_dict(rp)

    # -------------------------------------------------------------- sıralama
    def rank_teams(self, qualification_matches, mode: str = "current", lottery: Optional[Dict[str, int]] = None):
        lottery = {str(k): to_int(v) for k, v in (lottery or {}).items()}
        stats: Dict[str, Dict[str, Any]] = defaultdict(lambda: {
            "total_sp": 0, "wins": 0, "ties": 0, "losses": 0, "matches_played": 0,
            "total_score": 0, "sum_no_penalty": 0, "sum_auto": 0, "sum_pota": 0,
            "robot_matches": 0, "sum_robot_auto": 0,
            "yellow_cards": 0, "red_cards": 0,
            "ranking_points_detail": {"result": 0, "auto_bonus": 0, "bottle_bonus": 0},
        })

        for match in qualification_matches:
            if match.get("status") != "completed":
                continue
            sd = as_dict(match.get("scoring_data"))
            red_team_list = [str(t) for t in as_list(match.get("red_alliance"))]
            blue_team_list = [str(t) for t in as_list(match.get("blue_alliance"))]
            calc = self.calculate_match(sd)
            scores = {}
            for side in ("red", "blue"):
                raw = match.get(f"{side}_score")
                scores[side] = to_int(raw) if raw is not None else calc[side]["total_score"]

            rp = as_dict(sd.get("ranking_points"))
            team_rp = as_dict(rp.get("teams"))
            if not team_rp:
                team_rp = self.calculate_ranking_points(
                    match.get("match_type", "qualification"), scores["red"], scores["blue"],
                    sd, red_team_list, blue_team_list,
                )["teams"]

            surrogates = {str(t) for t in as_list(match.get("surrogate_teams"))}
            for side, teams in (("red", red_team_list), ("blue", blue_team_list)):
                other = "blue" if side == "red" else "red"
                side_data = self._norm(sd.get(side))
                side_status = as_dict(as_dict(sd.get("team_statuses")).get(side))
                for idx, team in enumerate(teams, start=1):
                    # Fikstürdeki yedek (surrogate) takım için bu maç sıralamaya sayılmaz.
                    # "Robot yok" işaretli takım yedek değildir: maç oynanmış sayılır, 0 SP.
                    if team in surrogates:
                        continue
                    s = stats[team]
                    trp = as_dict(team_rp.get(team))
                    s["total_sp"] += to_int(trp.get("total"))
                    for k in s["ranking_points_detail"]:
                        s["ranking_points_detail"][k] += to_int(trp.get(k))
                    s["matches_played"] += 1
                    s["total_score"] += scores[side]
                    s["sum_no_penalty"] += calc[side]["extras"]["score_without_penalties"]
                    s["sum_auto"] += calc[side]["autonomous_total"]
                    if str(side_status.get(f"r{idx}") or "") not in ROBOT_ABSENT_STATUSES:
                        s["robot_matches"] += 1
                        s["sum_robot_auto"] += calc[side]["autonomous_total"]
                    s["sum_pota"] += calc[side]["extras"]["pota_points"]
                    if scores[side] > scores[other]:
                        s["wins"] += 1
                    elif scores[side] == scores[other]:
                        s["ties"] += 1
                    else:
                        s["losses"] += 1
                    s["yellow_cards"] += side_data["yellow_card"]
                    if side_data.get(f"red_card_r{idx}"):
                        s["red_cards"] += 1

        ranked = []
        for team, s in stats.items():
            n = s["matches_played"] or 0
            avg = lambda v: round(v / n, 2) if n else 0.0  # noqa: E731
            row = {
                "team": team,
                "total_sp": s["total_sp"],
                "wins": s["wins"],
                "ties": s["ties"],
                "losses": s["losses"],
                "matches_played": n,
                "average_score": avg(s["total_score"]),
                "average_no_penalty": avg(s["sum_no_penalty"]),
                "average_auto": avg(s["sum_auto"]),
                "average_pota": avg(s["sum_pota"]),
                # Otonom Mod Ödülü için: yalnız takımın robotunun oynadığı maçlar
                "robot_matches": s["robot_matches"],
                "average_robot_auto": round(s["sum_robot_auto"] / s["robot_matches"], 2) if s["robot_matches"] else 0.0,
                "yellow_cards": s["yellow_cards"],
                "red_cards": s["red_cards"],
                "ranking_points_detail": s["ranking_points_detail"],
                "lottery": lottery.get(team),
            }
            row["tie_breaker_key"] = self._ranking_key(row)
            row["tie_breaker"] = self._tie_breaker_detail(row)
            ranked.append(row)

        ranked.sort(key=lambda r: r["tie_breaker_key"], reverse=True)
        for i, row in enumerate(ranked, start=1):
            row["rank"] = i
        # Kura gerektiren eşitlikleri işaretle (ilk dört ölçüt aynı, kura çekilmemiş)
        for a_row, b_row in zip(ranked, ranked[1:]):
            if a_row["tie_breaker_key"][:4] == b_row["tie_breaker_key"][:4]:
                for r in (a_row, b_row):
                    if r["lottery"] is None:
                        r["needs_lottery"] = True
        return ranked

    def lottery_groups(self, ranked: List[Dict[str, Any]]) -> List[List[str]]:
        """Toplam SP ve üç ortalaması aynı olan takım grupları (kura gerekir)."""
        groups: Dict[tuple, List[str]] = defaultdict(list)
        for row in ranked:
            groups[tuple(row["tie_breaker_key"][:4])].append(str(row["team"]))
        return [teams for teams in groups.values() if len(teams) > 1]

    def _ranking_key(self, row: Dict[str, Any]) -> tuple:
        try:
            team_num = int(str(row["team"]).strip())
        except (TypeError, ValueError):
            team_num = 0
        lottery = row.get("lottery")
        return (
            row["total_sp"],
            row["average_no_penalty"],
            row["average_auto"],
            row["average_pota"],
            lottery if lottery is not None else -1,
            -team_num,
        )

    def _tie_breaker_detail(self, row: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            {"id": "total_sp", "label": "Toplam SP", "order": "desc", "value": row["total_sp"]},
            {"id": "average_no_penalty", "label": "Ort. puan (cezasız)", "order": "desc", "value": row["average_no_penalty"]},
            {"id": "average_auto", "label": "Ort. OKS puanı", "order": "desc", "value": row["average_auto"]},
            {"id": "average_pota", "label": "Ort. pota puanı", "order": "desc", "value": row["average_pota"]},
            {"id": "lottery", "label": "Kura", "order": "desc", "value": row.get("lottery")},
        ]

    def tiebreaker_labels(self) -> List[Dict[str, str]]:
        return [{"id": d["id"], "label": d["label"]} for d in self._tie_breaker_detail({
            "total_sp": 0, "average_no_penalty": 0, "average_auto": 0, "average_pota": 0,
        })]

    # ---------------------------------------------------------------- teftiş
    def inspection_checklist(self) -> Dict[str, Any]:
        """
        Robot Teftiş Kontrol Çizelgesi (12.12.2026 metni): 7 kategori, 35 madde.

        na_allowed: robotta bulunmayabilen donanım ("Yok" işaretlenebilir).
        measurements: müfettişin girdiği ölçümler; eşiği yazılım denetler.
        """
        def item(item_id, text, ref, na_allowed=False):
            entry = {"id": item_id, "text": text, "ref": ref}
            if na_allowed:
                entry["na_allowed"] = True
            return entry

        return {
            "version": "2026-12-12",
            "title": "Robot Teftiş Kontrol Çizelgesi",
            "categories": [
                {"id": "1", "title": "Boyut ve Başlangıç", "items": [
                    item("1.1", "Robot 460 mm'lik küp hacmine sığıyor mu? (Çıkıntılar en fazla 6,5 mm)", "Kılavuz 3.1.1"),
                    item("1.2", "Robot başlangıçta \"kendinden destekli\" mi? (Dış destek almadan durabiliyor mu?)", "Kılavuz 3.1.2"),
                    item("1.3", "Robot, tüm uzantılarıyla şaseye göre sabit 46 × 76 cm'lik dikdörtgenin içinde kalıyor mu?", "Kılavuz 3.1.4"),
                ]},
                {"id": "2", "title": "Mekanik ve Güvenlik", "items": [
                    item("2.1", "Açıkta keskin kenar, sivri uç ve tehlikeli parça yok mu?", "Kılavuz 3.1.7"),
                    item("2.2", "Tekerlekler ve mekanizmalar sahaya/yer matına zarar vermeyecek yapıda mı?", "Kılavuz 3.1.6"),
                    item("2.3", "Pnömatik ve hidrolik sistem yok mu?", "Kılavuz 3.1.11"),
                    item("2.4", "Tüm elektronik kartlar koruyucu bir kap (3D baskı vb.) içinde mi?", "Kılavuz 3.1.12"),
                ]},
                {"id": "3", "title": "Elektrik ve Enerji", "items": [
                    item("3.1", "Pil: Tek adet, 12 V NiMH paket (2000-3300 mAh), XT30 konnektörlü ve hasarsız mı? "
                                "(Kurşun-asit, LiPo ve Li-ion kullanılamaz)", "Kılavuz 3.5.6"),
                    item("3.2", "Ana Enerji Anahtarı: Mevcut, \"ANA ŞALTER\" etiketli ve dışarıdan ulaşılabilir mi? "
                                "(En az 20 A dayanımlı)", "Kılavuz 3.5.11"),
                    item("3.3", "Sigorta: Pil ile Ana Enerji Anahtarı arasında, pil konnektöründen en fazla 20 cm uzakta, "
                                "en fazla 20 A bıçak tipi tek ana sigorta var mı?", "Kılavuz 3.5.12"),
                    item("3.4", "Kablo Renkleri: Pozitif (+ kırmızı/sarı vb.) ve Negatif (- siyah/mavi) ayrılmış mı?", "Kılavuz 3.5.16"),
                    item("3.5", "Yalıtım: Pil kablo uçları ve bağlantılar tamamen yalıtılmış mı?", "Kılavuz 3.5.10"),
                    item("3.6", "Kablo Kesitleri: Ana güç ve motor hatları en az 1,5 mm² (ya da 16 AWG silikon kablo) mi? "
                                "(Pil paketinin üreticiden gelen kabloları hariç; diğer hatlar için oyun kılavuzundaki "
                                "kablo kesiti tablosu)", "Kılavuz 3.5.15"),
                    item("3.7", "Yardımcı işlemci ana pilden regülatörle besleniyor mu?", "Kılavuz 3.5.6", na_allowed=True),
                    item("3.8", "Robotta pil geriliminden yüksek gerilim üreten yükseltici (boost) regülatör yok mu?", "Kılavuz 3.5.4"),
                    item("3.9", "Robotta ana pil dışında pil, powerbank ya da süper kapasitör yok mu?", "Kılavuz 3.5.6"),
                    item("3.10", "Şase iletken ya da toprak hattı olarak kullanılmıyor mu? Pil sabitlenmiş ve keskin "
                                 "kenarlardan yalıtılmış mı?", "Kılavuz 3.5.13, 3.5.9"),
                ]},
                {"id": "4", "title": "Aktüatörler", "items": [
                    item("4.1", "DC Motor: En fazla 8 adet, fırçalı ve sargı direnci en az 1,0 Ω mu? "
                                "(Ölçümde 0,9 Ω'a kadar kabul edilir)", "Kılavuz 3.4.1, 3.4.5"),
                    item("4.2", "Servo: En fazla 12 adet, en fazla 6 V ile çalışıyor ve tork ÷ hız sonucu en fazla 310 mu?",
                         "Kılavuz 3.4.3, 3.4.5"),
                    item("4.3", "Motor sürücüleri kurala uygun mu? (9-18 V aralığını kapsar; kanal başına sürekli akımı "
                                "motorun kilitlenme akımından az değildir)", "Kılavuz 3.5.3"),
                    item("4.4", "Aktüatörler üzerinde izin verilmeyen değişiklik yok mu?", "Kılavuz 3.4.6"),
                    item("4.5", "Aktüatörler röle veya alternatif akımla değil, motor sürücülerle mi kontrol ediliyor?", "Kılavuz 3.4.7"),
                    item("4.6", "Soğutma Fanı (varsa): En fazla 12 V ile çalışıyor ve en fazla 1 A çekiyor mu? Hava akımı "
                                "oyun parçaları ya da robot hareketi için kullanılmıyor mu?", "Kılavuz 3.4.4", na_allowed=True),
                ]},
                {"id": "5", "title": "Kontrol ve Haberleşme", "items": [
                    item("5.1", "Mikrodenetleyici: Ana mikrodenetleyici Wi-Fi'lı ESP32 ailesinden mi?", "Kılavuz 3.5.1"),
                    item("5.2", "Operatör konsolu ile sadece \"tek bir\" mikrodenetleyici mi haberleşiyor?", "Kılavuz 3.5.1"),
                    item("5.3", "Bağlantı kesilince robot 0,5 saniyede duruyor mu?", "Kılavuz 3.5.17"),
                    item("5.4", "Operatör konsolundaki DURDUR tuşu tüm aktüatörleri durduruyor mu?", "Kılavuz 3.5.17"),
                    item("5.5", "OKS'de 30 saniye sonunda robot kendiliğinden duruyor mu?", "Kılavuz 3.5.17"),
                    item("5.6", "Wi-Fi ağ adı (SSID) takım numarasıyla başlıyor ve ağ WPA2 ile şifreli mi?", "Kılavuz 3.5.17"),
                    item("5.7", "Yardımcı işlemci (varsa) aktüatör sürmüyor ve robot dışındaki hiçbir cihazla iletişim "
                                "kurmuyor mu?", "Kılavuz 3.5.2", na_allowed=True),
                ]},
                {"id": "6", "title": "İşaretleme ve Kimlik", "items": [
                    item("6.1", "İki adet Robot İşareti (zıt yönlerde, en az 17 × 6,5 cm) mevcut mu?", "Kılavuz 3.3.1"),
                    item("6.2", "Takım numarası beyaz renkte ve rakam yüksekliği en az 5,5 cm mi?", "Kılavuz 3.3.3"),
                    item("6.3", "Kırmızı ve mavi işaret setlerinin ikisi de mevcut mu; arka plan düz renkli ve opak mı?", "Kılavuz 3.3.2"),
                ]},
                {"id": "7", "title": "Genel ve Etik", "items": [
                    item("7.1", "Robot öğrenciler tarafından mı monte edilmiş? (Sözlü teyit)", "Kılavuz 3.1"),
                    item("7.2", "Motor ve Sürücü Beyan Formu ve gerekli teknik veri sayfaları sunuldu mu?", "Kılavuz 3.1, 3.4.1, 3.4.3"),
                ]},
            ],
            "measurements": [
                # Kılavuz 3.1.1: 460 mm küp; esnek malzemeler, cıvata ve somun başları ile
                # bağlantı elemanları bu sınırın en fazla 6,5 mm dışına taşabilir.
                {"id": "size_mm", "item": "1.1", "label": "En büyük kenar (çıkıntılar hariç)", "unit": "mm", "max": 460},
                {"id": "protrusion_mm", "item": "1.1", "label": "En büyük çıkıntı (esnek malzeme, cıvata/somun başı)",
                 "unit": "mm", "max": 6.5},
                {"id": "fuse_a", "item": "3.3", "label": "Ana sigorta", "unit": "A", "max": 20},
                {"id": "motor_count", "item": "4.1", "label": "DC motor sayısı", "max": 8, "integer": True},
                {"id": "motor_min_ohm", "item": "4.1", "label": "En düşük sargı direnci", "unit": "Ω", "min": 0.9},
                {"id": "servo_count", "item": "4.2", "label": "Servo sayısı", "max": 12, "integer": True},
                {"id": "servo_max_ratio", "item": "4.2", "label": "En yüksek tork ÷ hız", "max": 310},
            ],
        }

    # ---------------------------------------------------------------- ödüller
    # Kaynak: Oyun Kılavuzu "Ödüller" bölümü (13.12.2026'da okunan metin). Adlar kılavuzdaki
    # adlardır; açıklamalar jüri ödüllerinde ve Otonom Mod'da kılavuzun "Kısaca" satırıdır.
    award_template_title = "Geri Dönüştür ödül şablonu"
    # Kılavuz 6: "Jüri pit görüşmeleri her takım için 8 dakikadır."
    judging_duration_minutes = 8
    # Kılavuz: "Bir takım en fazla bir jüri ödülü alabilir (Jüri Özel Ödülü HARİÇ); robot
    # performansına dayalı ödüller bundan bağımsızdır." Ödül Atama'da uyarı olarak denetlenir.
    award_rules = {
        "one_jury_award_per_team": True,
        "jury_limit_exempt_prefixes": [JURY_SPECIAL_AWARD],
    }

    def playoff_award_names(self) -> Dict[str, List[str]]:
        return {
            "champion": ["Kazanan İttifak Ödülü (1)", "Kazanan İttifak Ödülü (2)"],
            "finalist": ["Finalist İttifak Ödülü (1)", "Finalist İttifak Ödülü (2)"],
        }

    def award_templates(self) -> List[Dict[str, Any]]:
        return [
            jury_award("İlham Verici Takım Ödülü", "🏆",
                       "Robotuyla, takım çalışmasıyla ve çevresine kattıklarıyla herkese örnek olan takımın ödülü. "
                       "Jüri bu üç alanı birlikte değerlendirir."),
            jury_award("Yaratıcı Tasarım Ödülü", "✏️",
                       "Robotunda akıllıca ve özgün bir fikir kullanan takımın ödülü. Örneğin şişeyi ya da topu "
                       "yeni bir yolla tutan, taşıyan veya atan bir mekanizma."),
            jury_award("Kontrol Ödülü", "🎮",
                       "Robotunu sensörler ve akıllı yazılımla en iyi yöneten takımın ödülü. Robotun bazı kararları "
                       "kendi başına doğru verebilmesi bu ödülün özüdür."),
            jury_award("Kalite Ödülü", "⭐",
                       "Sağlam, düzenli ve güvenli yapılmış robotun ödülü. Kabloları toplu, parçaları sıkı, "
                       "her maçta aynı işi aynı güvenle yapan bir robot düşünün."),
            jury_award("İletişim Ödülü", "📣",
                       "Bildiklerini okuluyla, çevresiyle ve diğer takımlarla paylaşan, mühendis ve uzmanlarla "
                       "tanışıp onlardan öğrenen takımın ödülü."),
            jury_award("Takım Ruhu Ödülü", "💪",
                       "Herkesin söz hakkı olduğu, birbirine destek olan ve birlikte eğlenerek çalışan takımın ödülü."),
            jury_award("Usta-Çırak Ödülü", "🤝",
                       "Lise öğrencilerinin ortaokul öğrencilerine en iyi rehberlik ettiği takımın ödülü. "
                       "Ustalar öğretir, çıraklar öğrenir ve takıma katkı verir."),
            jury_award(JURY_SPECIAL_AWARD + " (Parlak Takım Ödülü)", "💎",
                       "Başka bir ödülün tanımına tam uymayan ama çabası ve gelişimiyle jüriyi çok etkileyen takıma verilir."),
            # Kılavuzdaki "Robot Performansına Dayalı Ödüller" sırası: Kazanan İttifak,
            # Finalist İttifak, Otonom Mod.
            *alliance_awards(
                self.playoff_award_names(),
                champion_text="Robot Performansı 1.’lik Ödülü. Play-off finalini (M10, oynanırsa M11) kazanan ittifaka verilir.",
                finalist_text="Robot Performansı 2.’lik Ödülü. Play-off finalini (M10, oynanırsa M11) kaybeden ittifaka verilir.",
            ),
            performance_award(AUTONOMOUS_AWARD, "🤖",
                              "Robotunun ilk 30 saniyede, kimse kumandaya dokunmadan en çok ve en doğru işi yaptığı "
                              "takımın ödülü. Sıralama maçlarındaki ortalama OKS puanı ve jüri gözlemi birlikte değerlendirilir.",
                              auto="auto_average"),
        ]

    def award_suggestions(self, ranked: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        Otonom Mod Ödülü adayları: sıralama maçlarında ortalama OKS puanı en yüksek takımlar.
        Takımın robotunun oynamadığı maçlar (Robot Yok, Bypass, DQ) bu ortalamaya girmez.
        """
        def value(r):
            return r.get("average_robot_auto", r["average_auto"])

        def played(r):
            return r.get("robot_matches", r.get("matches_played"))

        rows = [r for r in ranked or [] if played(r)]
        if not rows:
            return {}
        rows.sort(key=lambda r: (-value(r), -r["total_sp"], str(r["team"])))
        cut = rows[:AUTONOMOUS_AWARD_CANDIDATES]
        last_value = value(cut[-1])
        # Son sıradaki değerle eşit olan takımlar dışarıda bırakılmaz
        cut += [r for r in rows[len(cut):] if value(r) == last_value]
        candidates = []
        for r in cut:
            place = 1 + sum(1 for o in rows if value(o) > value(r))
            candidates.append({
                "team": str(r["team"]),
                "value": value(r),
                "place": place,
                "tied": sum(1 for o in rows if value(o) == value(r)) > 1,
                "matches_played": played(r),
                "rank": r.get("rank"),
            })
        return {
            AUTONOMOUS_AWARD: {
                "basis": "Sıralama maçlarında ortalama OKS puanı",
                "note": "OKS puanı ittifak puanıdır: takımın robotunun oynadığı sıralama maçlarındaki "
                        "ittifak OKS puanlarının ortalaması alınır; Robot Yok, Bypass ve DQ maçları "
                        "hesaba katılmaz. Kılavuza göre bu ortalama "
                        "jüri gözlemiyle birlikte değerlendirilir; karar jürinindir.",
                "candidates": candidates,
            }
        }

    # -------------------------------------------------------------- play-off
    def playoff_winner(self, red_score: int, blue_score: int, scoring_data: Dict[str, Any]) -> Optional[str]:
        red_score, blue_score = to_int(red_score), to_int(blue_score)
        if red_score != blue_score:
            return "red" if red_score > blue_score else "blue"
        calc = self.calculate_match(scoring_data)
        r, b = calc["red"], calc["blue"]
        # 1) daha az ceza puanı veren, 2) OKS puanı yüksek, 3) pota puanı yüksek
        if r["penalty_total"] != b["penalty_total"]:
            return "red" if r["penalty_total"] < b["penalty_total"] else "blue"
        if r["autonomous_total"] != b["autonomous_total"]:
            return "red" if r["autonomous_total"] > b["autonomous_total"] else "blue"
        if r["extras"]["pota_points"] != b["extras"]["pota_points"]:
            return "red" if r["extras"]["pota_points"] > b["extras"]["pota_points"] else "blue"
        return None
