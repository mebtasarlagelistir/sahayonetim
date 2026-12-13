"""
Otonom Performans Raporu (Excel) - Sıralama Maçları

2. TG turnuvasının (veya verilen etkinliğin) tamamlanmış SIRALAMA maçlarındaki
otonom (OKS) performansını değerlendirir ve çok sayfalı, biçimlendirilmiş bir
Excel raporu üretir.

Tasarım ilkeleri
----------------
- Puan değerleri TEK kaynaktan gelir: src/core/scoring (ScoreCalculator,
  RankingPointsCalculator, RankingPointsConfig). Bu dosyada sabit puan yok.
- Otonom oyun-elemanı (bent/sarnıç) verisi İTTİFAK düzeyinde tutulur (2 robot
  birlikte). Yalnızca "başlangıç alanını terk" (auto_leave_r1/r2) robot bazlıdır.
  Bu nedenle:
    * Takımın TEKİL (kesin) otonom göstergesi  -> Terk başarısı (kendi robotu)
    * Takımın İTTİFAK göstergesi (paylaşımlı)   -> İttifak otonom puanı / küre / SP
  Rapor bu ayrımı açıkça belirtir.

Kullanım:  python scripts/otonom_rapor.py [event_id] [cikti.xlsx]
Varsayılan: aktif etkinlik, ./<EtkinlikAdi>_Otonom_Raporu.xlsx
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.core.scoring.calculator import ScoreCalculator  # noqa: E402
from src.core.scoring.config import ScoringConfig  # noqa: E402
from src.core.scoring.ranking_points import RankingPointsCalculator  # noqa: E402
from src.core.scoring.ranking_config import RankingPointsConfig  # noqa: E402

from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side  # noqa: E402
from openpyxl.utils import get_column_letter  # noqa: E402
from openpyxl.formatting.rule import ColorScaleRule  # noqa: E402

DB_PATH = ROOT / "src" / "resources" / "data.db"

# ------ Stil paleti ------
C_PRIMARY = "1F4E5F"   # koyu teal - başlık
C_HEADER = "2E7D8A"    # tablo başlığı
C_ACCENT = "E8F1F2"    # açık vurgu
C_BAND = "F4F8F9"      # zebra
C_GOOD = "C6EFCE"
C_MID = "FFEB9C"
C_BAD = "FFC7CE"
WHITE = "FFFFFF"

THIN = Side(style="thin", color="BFD3D6")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

F_TITLE = Font(name="Calibri", size=16, bold=True, color=WHITE)
F_SUB = Font(name="Calibri", size=10, italic=True, color="546E7A")
F_HEAD = Font(name="Calibri", size=10, bold=True, color=WHITE)
F_CELL = Font(name="Calibri", size=10, color="263238")
F_BOLD = Font(name="Calibri", size=10, bold=True, color="263238")

FILL_PRIMARY = PatternFill("solid", fgColor=C_PRIMARY)
FILL_HEADER = PatternFill("solid", fgColor=C_HEADER)
FILL_ACCENT = PatternFill("solid", fgColor=C_ACCENT)
FILL_BAND = PatternFill("solid", fgColor=C_BAND)

CENTER = Alignment(horizontal="center", vertical="center", wrap_text=True)
LEFT = Alignment(horizontal="left", vertical="center", wrap_text=True)
RIGHT = Alignment(horizontal="right", vertical="center")


def load_data(event_id: int):
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    ev = cur.execute("SELECT id, name FROM events WHERE id=?", (event_id,)).fetchone()
    if not ev:
        raise SystemExit(f"Etkinlik bulunamadi: {event_id}")

    teams = {}
    for r in cur.execute(
        "SELECT number, name, school, city FROM teams WHERE event_id=? ORDER BY number",
        (event_id,),
    ):
        teams[str(r["number"])] = {
            "name": r["name"] or "",
            "school": r["school"] or "",
            "city": r["city"] or "",
        }

    matches = cur.execute(
        """SELECT match_number, red_alliance, blue_alliance, scoring_data,
                  red_score, blue_score
           FROM match_schedule
           WHERE event_id=? AND match_type='qualification' AND status='completed'
           ORDER BY match_number""",
        (event_id,),
    ).fetchall()
    con.close()
    return ev["name"], teams, matches


def team_label(teams, num):
    num = str(num)
    nm = teams.get(num, {}).get("name", "")
    return f"{num} – {nm}" if nm else num


def build_records(teams, matches):
    """Maç başına ittifak otonom kayıtlarını ve takım-maç ham kayıtlarını üretir."""
    calc = ScoreCalculator()
    auto_min = RankingPointsConfig.get_threshold("auto_balls_min") or 4

    alliance_rows = []   # her maç için 2 satir (kirmizi/mavi)
    team_match_rows = []  # her takim-maç için 1 satir

    for m in matches:
        mno = m["match_number"]
        try:
            sd = json.loads(m["scoring_data"]) if m["scoring_data"] else {}
        except json.JSONDecodeError:
            sd = {}
        red = json.loads(m["red_alliance"]) if m["red_alliance"] else []
        blue = json.loads(m["blue_alliance"]) if m["blue_alliance"] else []

        for color, label, alliance in (("red", "Kırmızı", red), ("blue", "Mavi", blue)):
            data = sd.get(color, {}) or {}
            bd = calc._calculate_autonomous(data)
            auto_pts = sum(bd.values())
            balls = RankingPointsCalculator._calculate_auto_balls(data)
            got_rp = balls >= auto_min
            opp_balls = (
                data.get("auto_bent1_opponent", 0)
                + data.get("auto_bent2_opponent", 0)
                + data.get("auto_bent3_opponent", 0)
                + data.get("auto_tank_opponent", 0)
            )
            leave_r1 = bool(data.get("auto_leave_r1", False))
            leave_r2 = bool(data.get("auto_leave_r2", False))

            alliance_rows.append({
                "match": mno, "color": color, "color_tr": label,
                "t1": str(alliance[0]) if len(alliance) > 0 else "",
                "t2": str(alliance[1]) if len(alliance) > 1 else "",
                "leave_r1": leave_r1, "leave_r2": leave_r2,
                "bent1": data.get("auto_bent1_own", 0),
                "bent2c": data.get("auto_bent2_correct", 0),
                "bent2w": data.get("auto_bent2_wrong", 0),
                "bent3c": data.get("auto_bent3_correct", 0),
                "bent3w": data.get("auto_bent3_wrong", 0),
                "tank": data.get("auto_tank_own", 0),
                "balls": balls, "opp_balls": opp_balls,
                "auto_pts": auto_pts, "got_rp": got_rp,
            })

            # takim-maç ham kayitlari (terk robot bazli)
            for slot, tnum in enumerate(alliance[:2]):
                partner = alliance[1 - slot] if len(alliance) > 1 else ""
                own_leave = leave_r1 if slot == 0 else leave_r2
                team_match_rows.append({
                    "team": str(tnum), "match": mno, "color_tr": label,
                    "slot": f"R{slot + 1}", "partner": str(partner),
                    "own_leave": own_leave, "balls": balls,
                    "auto_pts": auto_pts, "got_rp": got_rp,
                })

    return alliance_rows, team_match_rows


def aggregate_teams(team_match_rows):
    agg = defaultdict(lambda: {
        "n": 0, "pts": 0, "balls": 0, "rp": 0,
        "leave_ok": 0, "best": None, "worst": None,
    })
    for r in team_match_rows:
        a = agg[r["team"]]
        a["n"] += 1
        a["pts"] += r["auto_pts"]
        a["balls"] += r["balls"]
        a["rp"] += 1 if r["got_rp"] else 0
        a["leave_ok"] += 1 if r["own_leave"] else 0
        a["best"] = r["auto_pts"] if a["best"] is None else max(a["best"], r["auto_pts"])
        a["worst"] = r["auto_pts"] if a["worst"] is None else min(a["worst"], r["auto_pts"])
    return agg


# ----------------- Excel yardimcilari -----------------

def style_header(ws, row, ncols, start_col=1):
    for c in range(start_col, start_col + ncols):
        cell = ws.cell(row=row, column=c)
        cell.fill = FILL_HEADER
        cell.font = F_HEAD
        cell.alignment = CENTER
        cell.border = BORDER


def set_widths(ws, widths, start_col=1):
    for i, w in enumerate(widths):
        ws.column_dimensions[get_column_letter(start_col + i)].width = w


def write_summary(ws, ev_name, teams, matches, alliance_rows, agg, snapshot):
    ws.sheet_view.showGridLines = False
    set_widths(ws, [3, 30, 22, 22, 22, 18])

    ws.merge_cells("B2:F2")
    t = ws["B2"]
    t.value = "OTONOM (OKS) PERFORMANS RAPORU"
    t.font = F_TITLE
    t.fill = FILL_PRIMARY
    t.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[2].height = 34
    for col in "CDEF":
        ws[f"{col}2"].fill = FILL_PRIMARY

    ws.merge_cells("B3:F3")
    ws["B3"].value = f"{ev_name}  •  Sıralama Maçları  •  Anlık görüntü: {snapshot}"
    ws["B3"].font = F_SUB

    n_alliances = len(alliance_rows)
    avg_pts = sum(a["auto_pts"] for a in alliance_rows) / n_alliances if n_alliances else 0
    avg_balls = sum(a["balls"] for a in alliance_rows) / n_alliances if n_alliances else 0
    rp_rate = sum(1 for a in alliance_rows if a["got_rp"]) / n_alliances if n_alliances else 0
    leave_cells = sum(int(a["leave_r1"]) + int(a["leave_r2"]) for a in alliance_rows)
    leave_rate = leave_cells / (n_alliances * 2) if n_alliances else 0

    row = 5
    ws.cell(row=row, column=2, value="GENEL İSTATİSTİKLER").font = F_BOLD
    ws.cell(row=row, column=2).fill = FILL_ACCENT
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
    for col in range(3, 7):
        ws.cell(row=row, column=col).fill = FILL_ACCENT
    row += 1

    stats = [
        ("Değerlendirilen tamamlanmış maç", f"{len(matches)}"),
        ("Toplam ittifak-maç gözlemi", f"{n_alliances}"),
        ("Katılan takım sayısı", f"{len(teams)}"),
        ("İttifak başına ort. otonom puan", f"{avg_pts:.1f}"),
        ("İttifak başına ort. otonom küre", f"{avg_balls:.2f}"),
        ("Otonom SP kazanma oranı (≥%d küre)" % (RankingPointsConfig.get_threshold('auto_balls_min') or 4), f"%{rp_rate*100:.0f}"),
        ("Robot başına terk başarısı", f"%{leave_rate*100:.0f}"),
    ]
    for k, v in stats:
        ws.cell(row=row, column=2, value=k).font = F_CELL
        c = ws.cell(row=row, column=4, value=v)
        c.font = F_BOLD
        c.alignment = LEFT
        row += 1

    # En iyi ittifak-maç otonom puanlari
    row += 1
    ws.cell(row=row, column=2, value="EN YÜKSEK OTONOM PUANLI İTTİFAK-MAÇLAR").font = F_BOLD
    ws.cell(row=row, column=2).fill = FILL_ACCENT
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
    for col in range(3, 7):
        ws.cell(row=row, column=col).fill = FILL_ACCENT
    row += 1
    top_all = sorted(alliance_rows, key=lambda a: a["auto_pts"], reverse=True)[:5]
    for a in top_all:
        txt = f"Maç {a['match']} – {a['color_tr']}: {team_label(teams, a['t1'])} & {team_label(teams, a['t2'])}"
        ws.cell(row=row, column=2, value=txt).font = F_CELL
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=5)
        c = ws.cell(row=row, column=6, value=f"{a['auto_pts']} puan")
        c.font = F_BOLD
        c.alignment = LEFT
        row += 1

    # En yuksek ittifak otonom puan ort. takimlar
    row += 1
    ws.cell(row=row, column=2, value="OTONOM PUAN ORTALAMASI EN YÜKSEK TAKIMLAR (ittifak)").font = F_BOLD
    ws.cell(row=row, column=2).fill = FILL_ACCENT
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
    for col in range(3, 7):
        ws.cell(row=row, column=col).fill = FILL_ACCENT
    row += 1
    ranked = sorted(agg.items(), key=lambda kv: kv[1]["pts"] / kv[1]["n"], reverse=True)[:5]
    for tnum, a in ranked:
        ws.cell(row=row, column=2, value=team_label(teams, tnum)).font = F_CELL
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=5)
        c = ws.cell(row=row, column=6, value=f"{a['pts']/a['n']:.1f} puan/maç")
        c.font = F_BOLD
        c.alignment = LEFT
        row += 1

    # Yontem notlari
    row += 1
    ws.cell(row=row, column=2, value="YÖNTEM VE NOTLAR").font = F_BOLD
    ws.cell(row=row, column=2).fill = FILL_ACCENT
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
    for col in range(3, 7):
        ws.cell(row=row, column=col).fill = FILL_ACCENT
    row += 1
    notes = [
        "• Yalnızca tamamlanmış SIRALAMA maçları değerlendirildi (deneme/playoff hariç).",
        "• Otonom oyun-elemanı (bent/sarnıç) verisi İTTİFAK düzeyinde tutulur; bu nedenle",
        "   bir ittifaktaki iki takıma aynı otonom puan/küre PAYLAŞIMLI olarak yansıtılır.",
        "• Takımın KESİN tekil göstergesi 'Terk Başarısı'dır (auto_leave robot bazlı kayıt).",
        "• 'Otonom SP' = ittifak otonomda kendi rengine ≥%d küre bırakırsa kazanılan +%d SP."
        % (RankingPointsConfig.get_threshold('auto_balls_min') or 4, RankingPointsConfig.SP_RULES['auto_4_balls']),
        "• Tüm puan değerleri sistemin tek kaynağı olan scoring config'inden alınmıştır.",
    ]
    for n in notes:
        ws.cell(row=row, column=2, value=n).font = F_CELL
        ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
        ws.cell(row=row, column=2).alignment = LEFT
        row += 1

    # Otonom puan cetveli
    row += 1
    ws.cell(row=row, column=2, value="OTONOM PUAN CETVELİ (config)").font = F_BOLD
    ws.cell(row=row, column=2).fill = FILL_ACCENT
    ws.merge_cells(start_row=row, start_column=2, end_row=row, end_column=6)
    for col in range(3, 7):
        ws.cell(row=row, column=col).fill = FILL_ACCENT
    row += 1
    a = ScoringConfig.AUTONOMOUS_RULES
    rules = [
        ("Başlangıç alanını terk (robot başına)", a["leave_start_area"]["points_per_robot"]),
        ("Bent Seviye 1 (küre)", a["bent_level_1"]["points_per_ball"]),
        ("Bent Seviye 2 – doğru", a["bent_level_2"]["correct_color_number"]["points"]),
        ("Bent Seviye 2 – yanlış", a["bent_level_2"]["wrong_number"]["points"]),
        ("Bent Seviye 3 – doğru", a["bent_level_3"]["correct_color_number"]["points"]),
        ("Bent Seviye 3 – yanlış", a["bent_level_3"]["wrong_number"]["points"]),
        ("Sarnıç (küre)", a["tanks"]["points_per_ball"]),
    ]
    for k, v in rules:
        ws.cell(row=row, column=2, value=k).font = F_CELL
        c = ws.cell(row=row, column=4, value=f"{v} puan")
        c.font = F_BOLD
        c.alignment = LEFT
        row += 1


def write_team_sheet(ws, teams, agg):
    headers = [
        "Sıra", "Takım No", "Takım Adı", "Maç",
        "İttifak Oto. Puanı (Toplam)", "İttifak Oto. Puanı (Maç Ort.)",
        "İttifak Oto. Küre (Maç Ort.)", "Otonom SP Oranı", "Otonom SP (Başarı/Maç)",
        "Terk Başarısı % (kendi)", "Terk (Başarı/Maç)",
        "En İyi Maç (puan)", "En Düşük Maç (puan)",
    ]
    set_widths(ws, [5, 10, 26, 6, 16, 16, 15, 12, 14, 13, 12, 11, 12])
    ws.freeze_panes = "A3"

    title = ws.cell(row=1, column=1, value="TAKIM OTONOM PERFORMANS ÖZETİ")
    title.font = Font(name="Calibri", size=13, bold=True, color=WHITE)
    title.fill = FILL_PRIMARY
    title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    for c in range(1, len(headers) + 1):
        ws.cell(row=1, column=c).fill = FILL_PRIMARY
    ws.row_dimensions[1].height = 26

    for i, h in enumerate(headers, start=1):
        ws.cell(row=2, column=i, value=h)
    style_header(ws, 2, len(headers))
    ws.row_dimensions[2].height = 40

    ranked = sorted(agg.items(), key=lambda kv: (kv[1]["pts"] / kv[1]["n"], kv[1]["rp"]), reverse=True)
    r = 3
    for rank, (tnum, a) in enumerate(ranked, start=1):
        n = a["n"]
        vals = [
            rank, tnum, teams.get(tnum, {}).get("name", ""), n,
            a["pts"], round(a["pts"] / n, 1), round(a["balls"] / n, 2),
            a["rp"] / n, f"{a['rp']}/{n}",
            a["leave_ok"] / n, f"{a['leave_ok']}/{n}",
            a["best"], a["worst"],
        ]
        band = FILL_BAND if rank % 2 == 0 else None
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = F_BOLD if c in (1, 6) else F_CELL
            cell.border = BORDER
            if c in (3,):
                cell.alignment = LEFT
            elif c in (9, 11):
                cell.alignment = CENTER
            else:
                cell.alignment = CENTER
            if band:
                cell.fill = band
        ws.cell(row=r, column=8).number_format = "0%"
        ws.cell(row=r, column=10).number_format = "0%"
        r += 1

    last = r - 1
    if last >= 3:
        for col in (6, 8, 10):  # ort puan, SP oranı, terk %
            L = get_column_letter(col)
            ws.conditional_formatting.add(
                f"{L}3:{L}{last}",
                ColorScaleRule(
                    start_type="min", start_color=C_BAD,
                    mid_type="percentile", mid_value=50, mid_color=C_MID,
                    end_type="max", end_color=C_GOOD,
                ),
            )


def write_alliance_sheet(ws, teams, alliance_rows):
    headers = [
        "Maç", "İttifak", "Takım 1", "Takım 2",
        "Terk R1", "Terk R2", "Bent1", "Bent2 D", "Bent2 Y", "Bent3 D", "Bent3 Y",
        "Sarnıç", "Oto. Küre", "Rakibe Yön.", "Otonom Puan", "Oto. SP",
    ]
    set_widths(ws, [6, 9, 22, 22, 8, 8, 7, 8, 8, 8, 8, 8, 9, 11, 12, 8])
    ws.freeze_panes = "A3"

    title = ws.cell(row=1, column=1, value="İTTİFAK – MAÇ OTONOM DETAYI")
    title.font = Font(name="Calibri", size=13, bold=True, color=WHITE)
    title.fill = FILL_PRIMARY
    title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    for c in range(1, len(headers) + 1):
        ws.cell(row=1, column=c).fill = FILL_PRIMARY
    ws.row_dimensions[1].height = 26

    for i, h in enumerate(headers, start=1):
        ws.cell(row=2, column=i, value=h)
    style_header(ws, 2, len(headers))
    ws.row_dimensions[2].height = 30

    rows = sorted(alliance_rows, key=lambda a: (a["match"], 0 if a["color"] == "red" else 1))
    r = 3
    for a in rows:
        vals = [
            a["match"], a["color_tr"],
            team_label(teams, a["t1"]), team_label(teams, a["t2"]),
            "✓" if a["leave_r1"] else "–", "✓" if a["leave_r2"] else "–",
            a["bent1"], a["bent2c"], a["bent2w"], a["bent3c"], a["bent3w"], a["tank"],
            a["balls"], a["opp_balls"], a["auto_pts"], "✓" if a["got_rp"] else "–",
        ]
        is_red = a["color"] == "red"
        band = PatternFill("solid", fgColor="FCEBEC") if is_red else PatternFill("solid", fgColor="EAF1FB")
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = F_BOLD if c == 15 else F_CELL
            cell.border = BORDER
            cell.alignment = LEFT if c in (3, 4) else CENTER
            cell.fill = band
        r += 1

    last = r - 1
    if last >= 3:
        L = get_column_letter(15)
        ws.conditional_formatting.add(
            f"{L}3:{L}{last}",
            ColorScaleRule(
                start_type="min", start_color=C_BAD,
                mid_type="percentile", mid_value=50, mid_color=C_MID,
                end_type="max", end_color=C_GOOD,
            ),
        )


def write_raw_sheet(ws, teams, team_match_rows):
    headers = [
        "Takım No", "Takım Adı", "Maç", "İttifak", "Slot", "Partner",
        "Terk (kendi)", "İttifak Oto. Küre", "İttifak Oto. Puanı", "Oto. SP",
    ]
    set_widths(ws, [10, 24, 6, 9, 7, 10, 12, 16, 16, 8])
    ws.freeze_panes = "A3"

    title = ws.cell(row=1, column=1, value="TAKIM – MAÇ HAM VERİ (şeffaflık)")
    title.font = Font(name="Calibri", size=13, bold=True, color=WHITE)
    title.fill = FILL_PRIMARY
    title.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    for c in range(1, len(headers) + 1):
        ws.cell(row=1, column=c).fill = FILL_PRIMARY
    ws.row_dimensions[1].height = 26

    for i, h in enumerate(headers, start=1):
        ws.cell(row=2, column=i, value=h)
    style_header(ws, 2, len(headers))
    ws.row_dimensions[2].height = 30

    rows = sorted(team_match_rows, key=lambda x: (x["team"], x["match"]))
    r = 3
    prev = None
    band_on = False
    for x in rows:
        if x["team"] != prev:
            band_on = not band_on
            prev = x["team"]
        vals = [
            x["team"], teams.get(x["team"], {}).get("name", ""), x["match"],
            x["color_tr"], x["slot"], team_label(teams, x["partner"]),
            "✓" if x["own_leave"] else "–", x["balls"], x["auto_pts"],
            "✓" if x["got_rp"] else "–",
        ]
        for c, v in enumerate(vals, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.font = F_CELL
            cell.border = BORDER
            cell.alignment = LEFT if c in (2, 6) else CENTER
            if band_on:
                cell.fill = FILL_BAND
        r += 1


def main():
    event_id = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if event_id is None:
        con = sqlite3.connect(str(DB_PATH))
        row = con.execute("SELECT id FROM events WHERE active=1 LIMIT 1").fetchone()
        con.close()
        if not row:
            raise SystemExit("Aktif etkinlik yok; event_id verin.")
        event_id = row[0]

    # Bu rapor İstanbul ve Su (2025-2026) alanlarına göre yazılmıştır. Başka oyunun
    # turnuvasında yanlış sonuç üretmemesi için çalışmaz.
    con = sqlite3.connect(str(DB_PATH))
    row = con.execute("SELECT data FROM events WHERE id=?", (event_id,)).fetchone()
    con.close()
    try:
        game_id = (json.loads(row[0] or "{}") if row else {}).get("game") or "istanbul_su_2025"
    except (TypeError, ValueError):
        game_id = "istanbul_su_2025"
    if game_id != "istanbul_su_2025":
        raise SystemExit(
            f"Bu rapor yalnız İstanbul ve Su turnuvaları içindir (etkinliğin oyunu: {game_id}). "
            "Geri Dönüştür'de takım başına ortalama OKS puanı Sıralama Detayları sayfasındadır."
        )

    ev_name, teams, matches = load_data(event_id)
    if not matches:
        raise SystemExit("Tamamlanmış sıralama maçı bulunamadı.")

    alliance_rows, team_match_rows = build_records(teams, matches)
    agg = aggregate_teams(team_match_rows)
    snapshot = datetime.now().strftime("%d.%m.%Y %H:%M")

    wb = Workbook()
    ws1 = wb.active
    ws1.title = "Özet"
    write_summary(ws1, ev_name, teams, matches, alliance_rows, agg, snapshot)
    write_team_sheet(wb.create_sheet("Takım Otonom"), teams, agg)
    write_alliance_sheet(wb.create_sheet("İttifak-Maç Detayı"), teams, alliance_rows)
    write_raw_sheet(wb.create_sheet("Takım-Maç Ham Veri"), teams, team_match_rows)

    safe = "".join(ch if ch.isalnum() else "_" for ch in ev_name).strip("_")
    out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / f"{safe}_Otonom_Performans_Raporu.xlsx")
    wb.save(out)
    print(f"Rapor olusturuldu: {out}")
    print(f"  Etkinlik: {ev_name} (id={event_id})")
    print(f"  Tamamlanmis siralama maci: {len(matches)} | takim: {len(teams)} | ittifak-mac: {len(alliance_rows)}")


if __name__ == "__main__":
    main()
