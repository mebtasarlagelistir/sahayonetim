"""
İstanbul ve Su (2025-2026) regresyon verisini üretir.

Bir etkinliğin tamamlanmış maçlarını veritabanından okur, BUGÜNKÜ kodla
skor, SP ve sıralamayı hesaplar ve tests/fixtures/istanbul_su_2tg.json
dosyasına yazar. tests/test_game_istanbul_su_regression.py bu dosyayı
okuyup oyun paketinin aynı sonuçları verdiğini doğrular.

Yalnızca oyun paketine geçişten ÖNCE bir kez çalıştırılır; dosya sonra
değiştirilmez. Takım adı/okul yazılmaz, yalnızca takım numarası ve puan verisi.

Kullanım:
    python scripts/golden_istanbul_su.py --db src/resources/data.db --event 136
"""

import argparse
import json
import os
import sqlite3
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from src.core.scoring.calculator import ScoreCalculator  # noqa: E402
from src.core.scoring.ranking_points import RankingPointsCalculator  # noqa: E402
from src.core.scoring.team_rankings import TeamRankingsCalculator  # noqa: E402

KEEP_KEYS = ("red", "blue", "team_statuses")


def load_matches(db_path, event_id):
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(
        "SELECT * FROM match_schedule WHERE event_id=? AND status='completed' "
        "ORDER BY match_type DESC, match_number",
        (event_id,),
    ).fetchall()
    con.close()
    out = []
    for r in rows:
        d = dict(r)
        sd = json.loads(d.get("scoring_data") or "{}")
        out.append({
            "match_number": d["match_number"],
            "match_type": d["match_type"],
            "status": d["status"],
            "red_alliance": json.loads(d["red_alliance"] or "[]"),
            "blue_alliance": json.loads(d["blue_alliance"] or "[]"),
            "surrogate_teams": json.loads(d.get("surrogate_teams") or "[]"),
            "red_score": d["red_score"],
            "blue_score": d["blue_score"],
            "scoring_data": {k: sd[k] for k in KEEP_KEYS if k in sd},
            "stored_ranking_points": sd.get("ranking_points"),
        })
    return out


def expected_for(matches):
    calc = ScoreCalculator()
    per_match = []
    for m in matches:
        sd = m["scoring_data"]
        red = calc.calculate_alliance_score("red", sd.get("red", {}), sd.get("blue", {}))
        blue = calc.calculate_alliance_score("blue", sd.get("blue", {}), sd.get("red", {}))
        rp = RankingPointsCalculator.calculate_ranking_points(
            match_type=m["match_type"],
            red_score=red["total_score"],
            blue_score=blue["total_score"],
            scoring_data=sd,
            red_alliance=m["red_alliance"],
            blue_alliance=m["blue_alliance"],
        )
        per_match.append({
            "match_type": m["match_type"],
            "match_number": m["match_number"],
            "red": red,
            "blue": blue,
            "ranking_points": rp,
        })
    quals = []
    for m in matches:
        if m["match_type"] != "qualification":
            continue
        q = dict(m)
        q["scoring_data"] = dict(m["scoring_data"])
        q["scoring_data"]["ranking_points"] = m["stored_ranking_points"]
        quals.append(q)
    rankings = TeamRankingsCalculator().calculate_team_rankings(quals)
    return {"per_match": per_match, "rankings": rankings}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.path.join(ROOT, "src", "resources", "data.db"))
    ap.add_argument("--event", type=int, required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "tests", "fixtures", "istanbul_su_2tg.json"))
    args = ap.parse_args()
    matches = load_matches(args.db, args.event)
    data = {"source_event": args.event, "matches": matches, "expected": expected_for(matches)}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"{len(matches)} maç yazıldı → {args.out}")


if __name__ == "__main__":
    main()
