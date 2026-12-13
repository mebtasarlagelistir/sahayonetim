"""
2025-2026 sezonu: İstanbul ve Su.

Mevcut puanlama sınıflarını (src/core/scoring) olduğu gibi sarar; davranış
değişmez. tests/test_game_istanbul_su_regression.py 2. TG verisiyle bunu
doğrular.
"""

from __future__ import annotations

from typing import Any, Dict, List

from src.core.scoring.calculator import ScoreCalculator
from src.core.scoring.config import ScoringConfig
from src.core.scoring.ranking_points import RankingPointsCalculator
from src.core.scoring.team_rankings import TeamRankingsCalculator

from .awards import alliance_awards, jury_award, performance_award
from .base import GameDefinition, as_dict, to_int


class IstanbulSuGame(GameDefinition):
    id = "istanbul_su_2025"
    name = "İstanbul ve Su"
    season = "2025-2026"
    description = "Bent, sarnıç ve kemer; 2 robotlu ittifaklar"

    timings = {
        "autonomous": 30,
        "transition": 5,
        "driver": 120,
        "endgame_warning": 30,
        "post_match": 10,
    }

    sp_columns = [
        {"id": "result", "label": "SP Sonuç", "short": "S"},
        {"id": "climb", "label": "SP Tırmanış", "short": "T"},
        {"id": "auto", "label": "SP Oto", "short": "O"},
    ]

    # Eski davranış: toplamları Maç Kontrol sayfası gönderir; "Robot Yok" yedek sayılır.
    server_authoritative = False
    no_show_is_surrogate = True

    # realtime.py'deki eski üst sınırlar
    _MAX_LIMITS = {"teleop_climb": 2}

    def __init__(self) -> None:
        self._calculator = ScoreCalculator()

    def frontend_constants(self) -> Dict[str, Any]:
        return ScoringConfig.to_frontend_constants()

    def sanitize(self, scoring_data: Dict[str, Any]) -> Dict[str, Any]:
        if not isinstance(scoring_data, dict):
            return scoring_data
        sanitized = dict(scoring_data)
        for key, value in scoring_data.items():
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                v = 0 if value < 0 else value
                limit = self._MAX_LIMITS.get(key)
                if limit is not None and v > limit:
                    v = limit
                sanitized[key] = v
        return sanitized

    def calculate_alliance(self, alliance: str, own: Dict[str, Any], opponent: Dict[str, Any]) -> Dict[str, Any]:
        return self._calculator.calculate_alliance_score(
            alliance=alliance,
            scoring_data=own or {},
            opponent_scoring_data=opponent or {},
        )

    def calculate_ranking_points(self, match_type, red_score, blue_score, scoring_data, red_alliance, blue_alliance):
        return RankingPointsCalculator.calculate_ranking_points(
            match_type=match_type,
            red_score=red_score,
            blue_score=blue_score,
            scoring_data=scoring_data,
            red_alliance=red_alliance,
            blue_alliance=blue_alliance,
        )

    def normalize_ranking_points(self, rp: Any) -> Dict[str, Any]:
        rp = as_dict(rp)
        normalized = {}
        for side in ("red", "blue"):
            side_rp = as_dict(rp.get(side))
            result = to_int(side_rp.get("result"))
            climb = to_int(side_rp.get("climb"))
            auto = to_int(side_rp.get("auto"))
            normalized[side] = {
                "result": result,
                "climb": climb,
                "auto": auto,
                "total": result + climb + auto,
            }
        return normalized

    def rank_teams(self, qualification_matches: List[Dict[str, Any]], mode: str = "current", lottery=None) -> List[Dict[str, Any]]:
        return TeamRankingsCalculator().calculate_team_rankings(qualification_matches, mode=mode)

    # 2. Tasarla Geliştir ödül listesi (8 jüri + 1 otonom + 4 ittifak).
    # static/js/awards.js içindeki eski sabit listenin aynısıdır.
    award_template_title = "2. Tasarla Geliştir ödül şablonu"

    def award_templates(self) -> List[Dict[str, Any]]:
        return [
            jury_award("İlham Verici Takım Şampiyonu", "🏆",
                       "Robot performansı, mühendislik süreci, işbirliği çalışmaları ve Tasarla Geliştir değerlerinde dengeli ve üstün başarı gösteren takıma verilir."),
            jury_award("İletişim Ödülü Şampiyonu", "📣",
                       "STEM topluluğu, kurumlar ve diğer takımlarla kurduğu etkili ve sürdürülebilir iletişim ile takım katkısıyla öne çıkan takıma verilir."),
            jury_award("Kalite Ödülü Şampiyonu", "⭐",
                       "Yüksek mühendislik standartlarıyla tasarlanmış, güvenilir, düzenli ve istikrarlı çalışan bir robot geliştiren takıma verilir."),
            jury_award("Kontrol Ödülü Şampiyonu", "🎮",
                       "Yazılım mimarisi, sensör kullanımı ve otonom/sürüş kontrolünde teknik üstünlük gösteren takıma verilir."),
            jury_award("Tasarım Ödülü Şampiyonu", "✏️",
                       "Özgün mekanik tasarım, yenilikçi ve iyi gerekçelendirilmiş mühendislik temelli tasarım ve güçlü dokümantasyon sergileyen takıma verilir."),
            jury_award("Takım Ruhu Ödülü Şampiyonu", "💪",
                       "Ekip çalışması, takım içi motivasyon, sahadaki pozitif tutum ve Tasarla Geliştir değerlerini en iyi yansıtan, çevresine ilham veren takıma verilir."),
            jury_award("Usta–Çırak Ödülü Şampiyonu", "🤝",
                       "Takım içi bilgi aktarımını, mentorluk yaklaşımını ve birlikte öğrenme kültürünü en etkili şekilde hayata geçiren takıma verilir."),
            jury_award("Jüri Özel Ödülü (Parlayan Takım Ödülü) Şampiyonu", "💎",
                       "Standart ödül kategorilerinin dışında olağanüstü çaba, dikkat çekici gelişim, özgün ve ilham verici yönüyle fark yaratan takıma verilir."),
            performance_award("Otonom Mod Ödülü Şampiyonu", "🤖",
                              "Otonom (otomatik) kontrol sürecinde doğru, tutarlı ve stratejik performans sergileyen takıma verilir."),
            *alliance_awards(),
        ]

    def tiebreaker_labels(self) -> List[Dict[str, str]]:
        return [
            {"id": "total_sp", "label": "Toplam SP"},
            {"id": "wins", "label": "Galibiyet"},
            {"id": "average_score", "label": "Ortalama Skor"},
            {"id": "red_cards", "label": "Kırmızı Kart (az)"},
            {"id": "yellow_cards", "label": "Sarı Kart (az)"},
            {"id": "auto_sp", "label": "SP Oto"},
            {"id": "climb_sp", "label": "SP Tırmanış"},
        ]
