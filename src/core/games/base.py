"""
Oyun tanımı arayüzü.

Her sezonun oyunu (ör. 2025-2026 İstanbul ve Su, 2026-2027 Geri Dönüştür)
bu sınıftan türeyen tek bir nesneyle temsil edilir. Puan hesabı, sıralama
puanı (SP), takım sıralaması, play-off beraberliği, süreler ve puan giriş
formlarının şeması bu nesneden okunur. Oyundan bağımsız kod (maç akışı,
fikstür, braket, ekranlar) yalnızca bu arayüzü kullanır.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

ALLIANCES = ("red", "blue")


def as_dict(value: Any) -> Dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except (TypeError, ValueError):
            return {}
    return {}


def as_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except (TypeError, ValueError):
            return [s for s in value.split(",") if s]
    return []


def to_int(value: Any) -> int:
    if isinstance(value, bool):
        return int(value)
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return 0


class GameDefinition:
    """Bir sezonun oyununu tanımlayan temel sınıf."""

    id: str = ""
    name: str = ""
    season: str = ""
    description: str = ""

    # Saniye cinsinden maç evreleri. endgame_warning 0 ise maç sonu uyarısı yok.
    timings: Dict[str, int] = {
        "autonomous": 30,
        "transition": 5,
        "driver": 120,
        "endgame_warning": 30,
        "post_match": 10,
    }

    # Sıralama/rapor ekranlarında gösterilecek SP bileşenleri.
    sp_columns: List[Dict[str, str]] = []

    # Sıralama eşitliği kurayla bozulabiliyor mu (kura sonuçları etkinlik verisinde saklanır)
    uses_lottery: bool = False

    # True: toplam skorlar yalnızca sunucuda, kaydedilen puan verisinden hesaplanır
    # (istemcinin gönderdiği toplam kullanılmaz) ve takım durumları maç kaydında saklanır.
    server_authoritative: bool = False

    # True: resmi maç, Baş Hakem puanlama yazılımında onaylamadan tamamlanamaz
    # (tablet arızası gibi durumda gerekçe yazılarak aşılır; gerekçe maç kaydında saklanır).
    requires_head_approval: bool = False

    # True: maç başında "Robot Yok" işaretlenen takım yedek (surrogate) sayılır ve o maç
    # sıralamasına hiç girmez. False: maç oynanmış sayılır, SP'yi oyun kuralı belirler.
    no_show_is_surrogate: bool = False

    # False: final maçları yalnız 6 ittifaklı çift eleme (M1–M11) ile kurulur; sıralamadan
    # tek eleme fikstürü üretilmez ve ekranlarda gösterilmez.
    single_elimination_playoff: bool = True

    # ------------------------------------------------------------------ bilgi
    def info(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "season": self.season,
            "description": self.description,
        }

    def state_durations(self) -> Dict[str, int]:
        """Maç durum makinesinin süreleri (saniye): durum adı -> süre."""
        t = self.timings
        return {
            "autonomous": int(t.get("autonomous", 30)),
            "prepare_teleop": int(t.get("transition", 5)),
            "driver_controlled": int(t.get("driver", 120)),
            "post_match": int(t.get("post_match", 10)),
        }

    def client_info(self) -> Dict[str, Any]:
        """Her sayfaya giden kısa oyun bilgisi (window.GAME_INFO ve şablonlar)."""
        return {
            **self.info(),
            "timings": dict(self.timings),
            "sp_columns": list(self.sp_columns),
            "server_authoritative": self.server_authoritative,
            "uses_lottery": self.uses_lottery,
            "single_elimination_playoff": self.single_elimination_playoff,
        }

    def public_schema(self) -> Dict[str, Any]:
        """Frontend'e giden oyun tanımı (/api/game/schema)."""
        return {
            **self.client_info(),
            "tiebreakers": self.tiebreaker_labels(),
            "scoring_schema": self.scoring_schema(),
            "breakdown_labels": self.breakdown_labels(),
            "constants": self.frontend_constants(),
        }

    def breakdown_labels(self) -> Dict[str, Dict[str, str]]:
        """calculate_alliance()['breakdown'] anahtarlarının ekranda görünen adları."""
        return {}

    # ---------------------------------------------------------------- puanlama
    def scoring_schema(self) -> Optional[Dict[str, Any]]:
        """Puan giriş formunun şeması. None: oyunun elle yazılmış formu var."""
        return None

    def frontend_constants(self) -> Dict[str, Any]:
        return {}

    def sanitize(self, scoring_data: Dict[str, Any]) -> Dict[str, Any]:
        """Bir ittifakın puan verisini güvenli aralığa çeker."""
        return scoring_data

    def scoring_inputs(self, scoring_data: Any) -> Dict[str, Any]:
        """Puanı belirleyen girişler; iki kaydı karşılaştırmak için tek biçimde."""
        return self.sanitize(dict(as_dict(scoring_data)))

    def calculate_alliance(self, alliance: str, own: Dict[str, Any], opponent: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

    def calculate_match(self, scoring_data: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        sd = as_dict(scoring_data)
        red = as_dict(sd.get("red"))
        blue = as_dict(sd.get("blue"))
        return {
            "red": self.calculate_alliance("red", red, blue),
            "blue": self.calculate_alliance("blue", blue, red),
        }

    def validate(self, scoring_data: Dict[str, Any]) -> List[str]:
        """Bir ittifakın verisi için uyarılar (kaydı engellemez)."""
        return []

    # --------------------------------------------------------------------- SP
    def calculate_ranking_points(
        self,
        match_type: str,
        red_score: int,
        blue_score: int,
        scoring_data: Dict[str, Any],
        red_alliance: List[str],
        blue_alliance: List[str],
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def normalize_ranking_points(self, rp: Any) -> Dict[str, Any]:
        return as_dict(rp)

    def ensure_ranking_points(self, matches: List[Dict[str, Any]], normalize: bool = False) -> None:
        """Kaydı olmayan maçların SP'sini hesaplayıp match['scoring_data'] içine yazar."""
        for m in matches:
            scoring_data = m.get("scoring_data") if isinstance(m.get("scoring_data"), dict) else {}
            rp = scoring_data.get("ranking_points")
            if not rp:
                rp = self.calculate_ranking_points(
                    match_type=m.get("match_type", "qualification"),
                    red_score=to_int(m.get("red_score")),
                    blue_score=to_int(m.get("blue_score")),
                    scoring_data=scoring_data,
                    red_alliance=as_list(m.get("red_alliance")),
                    blue_alliance=as_list(m.get("blue_alliance")),
                )
                scoring_data["ranking_points"] = rp
            elif normalize:
                scoring_data["ranking_points"] = self.normalize_ranking_points(rp)
            m["scoring_data"] = scoring_data

    # --------------------------------------------------------------- sıralama
    def rank_teams(
        self,
        qualification_matches: List[Dict[str, Any]],
        mode: str = "current",
        lottery: Optional[Dict[str, int]] = None,
    ) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def lottery_groups(self, ranked: List[Dict[str, Any]]) -> List[List[str]]:
        """Kurayla ayrılması gereken, diğer bütün ölçütlerde eşit takım grupları."""
        return []

    def tiebreaker_labels(self) -> List[Dict[str, str]]:
        return []

    # --------------------------------------------------------------- play-off
    def playoff_winner(self, red_score: int, blue_score: int, scoring_data: Dict[str, Any]) -> Optional[str]:
        """Play-off maçının kazananı: 'red', 'blue' ya da None (beraberlik → tekrar)."""
        if red_score > blue_score:
            return "red"
        if blue_score > red_score:
            return "blue"
        return None

    # ---------------------------------------------------- teftiş ve ödüller
    def inspection_checklist(self) -> Optional[Dict[str, Any]]:
        return None

    # Ödül şablonunun adı (Ödül Yönetimi'ndeki "şablon yükle" onayında görünür)
    award_template_title = ""
    # Jüri görüşmesinin varsayılan süresi (dakika); kurulumda değiştirilebilir.
    judging_duration_minutes = 10
    # Ödül atamada denetlenen kurallar (yalnız uyarı; kaydı engellemez)
    award_rules: Dict[str, Any] = {"one_jury_award_per_team": False}

    def playoff_award_names(self) -> Dict[str, List[str]]:
        """Play-off bitince kendiliğinden yazılan ittifak ödüllerinin adları (takım başına bir ad)."""
        from .awards import PLAYOFF_CHAMPION_AWARDS, PLAYOFF_FINALIST_AWARDS
        return {"champion": list(PLAYOFF_CHAMPION_AWARDS), "finalist": list(PLAYOFF_FINALIST_AWARDS)}

    def award_templates(self) -> List[Dict[str, Any]]:
        return []

    def award_suggestions(self, ranked: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """
        Saha verisinden çıkan ödül adayları: {ödül adı: {basis, note, candidates}}.

        ranked: rank_teams çıktısı (eleme maçları). Karar jüride kalır; bu liste
        yalnızca Ödül Atama sayfasında öneri olarak gösterilir.
        """
        return {}
