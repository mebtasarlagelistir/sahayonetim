"""
Playoff Braket Kağıdı (yazdırılabilir HTML) - 6 İttifak Çift Eleme

Aktif (veya verilen) etkinliğin playoff braketini, seçili ittifaklar ve takım
numaralarıyla DOLDURULMUŞ, geri kalan slotları (maç sonucuna bağlı) boş bırakan
ve elle skor/kazanan işaretlemeye uygun, yazdırılabilir bir braket kağıdı üretir.

- Braket veri kaynağı: match_schedule (match_type='final') + notes içindeki
  label/round/win_to/lose_to bilgisi. İttifak listesi: event_data.playoff.alliances.
- Çıktı tek dosyalık HTML'dir; tarayıcıda açıp Ctrl+P ile yazdırın
  (veya "PDF olarak kaydet"). Sayfa A4 yatay için biçimlendirilmiştir.

Kullanım:  python scripts/playoff_braket.py [event_id] [cikti.html]
"""
from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "src" / "resources" / "data.db"

ROUND_TR = {"upper": "Üst Kademe", "lower": "Alt Kademe", "final": "Büyük Final"}
COLOR_TR = {"red": "Kırmızı", "blue": "Mavi"}


def parse_notes(notes: str) -> dict:
    """'[playoff] a=b;c=d' -> {'a':'b','c':'d'}"""
    out = {}
    if not notes:
        return out
    body = notes.replace("[playoff]", "").strip()
    for part in body.split(";"):
        part = part.strip()
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def load(event_id: int):
    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    ev = cur.execute("SELECT id, name, data FROM events WHERE id=?", (event_id,)).fetchone()
    if not ev:
        raise SystemExit(f"Etkinlik bulunamadi: {event_id}")
    edata = json.loads(ev["data"]) if ev["data"] else {}
    alliances = (edata.get("playoff") or {}).get("alliances") or []

    teams = {}
    for r in cur.execute("SELECT number, name FROM teams WHERE event_id=?", (event_id,)):
        teams[str(r["number"])] = r["name"] or ""

    rows = cur.execute(
        """SELECT match_number, red_alliance, blue_alliance, status, notes
           FROM match_schedule
           WHERE event_id=? AND match_type='final'
           ORDER BY match_number""",
        (event_id,),
    ).fetchall()
    con.close()

    matches = {}
    for r in rows:
        meta = parse_notes(r["notes"])
        label = meta.get("label") or f"#{r['match_number']}"
        matches[label] = {
            "play_no": r["match_number"],
            "label": label,
            "round": meta.get("round", ""),
            "red": json.loads(r["red_alliance"]) if r["red_alliance"] else [],
            "blue": json.loads(r["blue_alliance"]) if r["blue_alliance"] else [],
            "win_to": meta.get("win_to"),
            "lose_to": meta.get("lose_to"),
            "gf": meta.get("gf"),
            "reset_to": meta.get("reset_to"),
            "status": r["status"],
        }
    return ev["name"], alliances, teams, matches


def seed_of(alliance_teams, alliances):
    """Bir takım listesinin kaçıncı ittifak (seed) olduğunu bulur (1-indeksli)."""
    s = set(str(t) for t in alliance_teams)
    for i, alli in enumerate(alliances):
        if set(str(t) for t in alli) == s and s:
            return i + 1
    return None


def derive_slot_sources(matches):
    """win_to/lose_to bilgisinden her maçın boş slotlarının kaynağını çıkarır."""
    src = {lbl: {"red": None, "blue": None} for lbl in matches}
    for lbl, m in matches.items():
        if m["win_to"] and ":" in m["win_to"]:
            tgt, slot = m["win_to"].split(":")
            if tgt in src:
                src[tgt][slot] = f"{lbl} Kazananı"
        if m["lose_to"] and ":" in m["lose_to"]:
            tgt, slot = m["lose_to"].split(":")
            if tgt in src:
                src[tgt][slot] = f"{lbl} Kaybedeni"
    # Büyük Final semantiği
    if "M10" in src:
        src["M10"]["red"] = "Üst Kademe Şampiyonu (M7 Kazananı)"
        src["M10"]["blue"] = "Alt Kademe Şampiyonu (M9 Kazananı)"
    if "M11" in src:
        src["M11"]["red"] = "Üst Kademe Şampiyonu"
        src["M11"]["blue"] = "Alt Kademe Şampiyonu"
    return src


def slot_html(color, teams_list, source, alliances, teams):
    seed = seed_of(teams_list, alliances) if teams_list else None
    chip = f'<span class="chip {color}">{COLOR_TR[color]}</span>'
    if teams_list:
        names = " · ".join(
            f'<b>{escape(str(t))}</b> {escape(teams.get(str(t), ""))}'.strip()
            for t in teams_list
        )
        seedtxt = f'<span class="seed">{seed}. İttifak</span>' if seed else ""
        body = f'{seedtxt}<div class="teams">{names}</div>'
        filled = "filled"
    else:
        srctxt = escape(source or "—")
        body = f'<div class="src">{srctxt}</div><div class="blank"></div>'
        filled = ""
    return (
        f'<div class="slot {color} {filled}">'
        f'<div class="slot-main">{chip}{body}</div>'
        f'<div class="scorebox"></div>'
        f"</div>"
    )


def footer_html(m):
    """Galip/Mağlup yönlendirme + 3.lük / şampiyon notları."""
    parts = []
    def fmt(target, kind):
        if not target or ":" not in target:
            return None
        tgt, slot = target.split(":")
        return f"{kind} → {tgt} ({COLOR_TR.get(slot, slot)})"
    w = fmt(m["win_to"], "Galip")
    if w:
        parts.append(w)
    if m["lose_to"]:
        l = fmt(m["lose_to"], "Mağlup")
        if l:
            parts.append(l)
    else:
        if m["label"] == "M9":
            parts.append("Mağlup → 3.lük")
        elif m["round"] == "lower":
            parts.append("Mağlup → Elenir")
    if m["label"] == "M10":
        parts = ["Üst şampiyonu kazanırsa: ŞAMPİYON", "Alt şampiyonu kazanırsa: M11 (rövanş)"]
    elif m["label"] == "M11":
        parts = ["Rövanş — Kazanan ŞAMPİYON", "(yalnızca alt şampiyonu M10'u kazandıysa oynanır)"]
    return '<div class="foot">' + " &nbsp;•&nbsp; ".join(escape(p) for p in parts) + "</div>"


def match_card(lbl, matches, src, alliances, teams):
    m = matches[lbl]
    rnd = ROUND_TR.get(m["round"], m["round"])
    head = (
        f'<div class="mhead"><span class="mlabel">{escape(lbl)}</span>'
        f'<span class="mno">Maç #{m["play_no"]}</span>'
        f'<span class="mrnd">{escape(rnd)}</span></div>'
    )
    red = slot_html("red", m["red"], src.get(lbl, {}).get("red"), alliances, teams)
    blue = slot_html("blue", m["blue"], src.get(lbl, {}).get("blue"), alliances, teams)
    win = '<div class="winner">Kazanan: <span class="opt">◯ Kırmızı</span> <span class="opt">◯ Mavi</span></div>'
    extra = ""
    if lbl == "M11":
        extra = " reset"
    return f'<div class="card{extra}">{head}{red}{blue}{win}{footer_html(m)}</div>'


def col(title, labels, matches, src, alliances, teams):
    cards = "".join(match_card(l, matches, src, alliances, teams) for l in labels if l in matches)
    sub = f'<div class="coltitle">{escape(title)}</div>' if title else ""
    return f'<div class="col">{sub}{cards}</div>'


def build_html(ev_name, alliances, teams, matches, snapshot):
    src = derive_slot_sources(matches)

    # İttifak listesi tablosu
    roster_rows = []
    for i, alli in enumerate(alliances, start=1):
        cap = str(alli[0]) if len(alli) > 0 else ""
        par = str(alli[1]) if len(alli) > 1 else ""
        roster_rows.append(
            f"<tr><td class='sd'>{i}</td>"
            f"<td><b>{escape(cap)}</b> {escape(teams.get(cap, ''))}</td>"
            f"<td><b>{escape(par)}</b> {escape(teams.get(par, ''))}</td></tr>"
        )
    roster = (
        "<table class='roster'><thead><tr><th>Seed</th><th>Kaptan</th>"
        "<th>Partner (Eş)</th></tr></thead><tbody>"
        + "".join(roster_rows) + "</tbody></table>"
    )

    upper = (
        col("1. Tur", ["M1", "M2"], matches, src, alliances, teams)
        + col("2. Tur", ["M3", "M4"], matches, src, alliances, teams)
        + col("Üst Final", ["M7"], matches, src, alliances, teams)
    )
    lower = (
        col("1. Tur", ["M5", "M6"], matches, src, alliances, teams)
        + col("2. Tur", ["M8"], matches, src, alliances, teams)
        + col("Alt Final", ["M9"], matches, src, alliances, teams)
    )
    gf = col("", ["M10", "M11"], matches, src, alliances, teams)

    css = """
    @page { size: A4 landscape; margin: 8mm; }
    * { box-sizing: border-box; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    body { font-family: 'Segoe UI', Calibri, Arial, sans-serif; color:#1b2a32; margin:0; padding:10px 14px; }
    h1 { font-size:18px; margin:0; color:#fff; }
    .top { background:#1F4E5F; padding:10px 14px; border-radius:6px; display:flex;
           justify-content:space-between; align-items:center; }
    .top .sub { color:#cfe3e7; font-size:11px; }
    .layout { display:flex; gap:14px; margin-top:10px; align-items:flex-start; }
    .roster { border-collapse:collapse; font-size:11px; min-width:230px; }
    .roster th { background:#2E7D8A; color:#fff; padding:4px 7px; text-align:left; }
    .roster td { border:1px solid #cdd; padding:4px 7px; }
    .roster td.sd { text-align:center; font-weight:bold; background:#E8F1F2; width:34px; }
    .brackets { flex:1; }
    .section { border:1px solid #c7d6da; border-radius:6px; margin-bottom:10px; break-inside:avoid; }
    .sechead { background:#2E7D8A; color:#fff; font-weight:bold; font-size:13px;
               padding:5px 10px; border-radius:5px 5px 0 0; }
    .sechead.lower { background:#7a5230; }
    .sechead.final { background:#7a2e58; }
    .rounds { display:flex; gap:12px; padding:10px; }
    .col { display:flex; flex-direction:column; gap:12px; justify-content:space-around; flex:1; }
    .coltitle { font-size:10px; color:#5a7178; font-weight:bold; text-transform:uppercase;
                letter-spacing:.5px; text-align:center; }
    .card { border:1.4px solid #9bb3b9; border-radius:6px; background:#fff; overflow:hidden; break-inside:avoid; }
    .card.reset { border-style:dashed; }
    .mhead { display:flex; align-items:center; gap:6px; background:#eef4f5; padding:3px 7px;
             border-bottom:1px solid #cdd; }
    .mlabel { font-weight:bold; background:#1F4E5F; color:#fff; border-radius:3px; padding:1px 6px; font-size:11px; }
    .mno { font-size:10px; color:#1b2a32; font-weight:bold; }
    .mrnd { font-size:9px; color:#5a7178; margin-left:auto; }
    .slot { display:flex; align-items:stretch; border-bottom:1px solid #e3eaec; }
    .slot.red { background:#fcecec; } .slot.blue { background:#eaf1fb; }
    .slot-main { flex:1; padding:4px 7px; min-height:30px; }
    .chip { display:inline-block; font-size:8px; font-weight:bold; color:#fff; border-radius:3px;
            padding:1px 5px; vertical-align:middle; }
    .chip.red { background:#c0392b; } .chip.blue { background:#2c5fa8; }
    .seed { font-size:9px; color:#5a7178; font-weight:bold; margin-left:5px; }
    .teams { font-size:11px; margin-top:2px; }
    .src { font-size:10px; color:#5a7178; font-style:italic; margin-left:5px; display:inline-block; }
    .blank { border-bottom:1.4px dotted #93a7ad; height:13px; margin:3px 4px 0 4px; }
    .scorebox { width:42px; border-left:1px dashed #b6c6ca; }
    .winner { font-size:10px; padding:3px 7px; border-top:1px solid #e3eaec; }
    .opt { margin-right:8px; }
    .foot { font-size:8.5px; color:#5a7178; padding:2px 7px 4px; }
    .note { font-size:10px; color:#5a7178; margin-top:6px; }
    """

    html = f"""<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8">
<title>{escape(ev_name)} — Playoff Braketi</title>
<style>{css}</style></head>
<body>
<div class="top">
  <div><h1>PLAYOFF BRAKETİ — 6 İttifak Çift Eleme</h1>
  <div class="sub">{escape(ev_name)} &nbsp;•&nbsp; FRC Figure 13-5 &nbsp;•&nbsp; Anlık görüntü: {escape(snapshot)}</div></div>
  <div class="sub">M11 yalnızca alt kademe<br>şampiyonu M10'u kazanırsa oynanır</div>
</div>

<div class="layout">
  <div>
    <div style="font-weight:bold;font-size:12px;margin:0 0 4px;color:#1F4E5F;">İTTİFAKLAR</div>
    {roster}
    <div class="note">3.'lük: <b>M9 Kaybedeni</b><br>
    Şampiyon: <b>M10</b> (gerekirse <b>M11</b>) galibi</div>
  </div>
  <div class="brackets">
    <div class="section"><div class="sechead">ÜST KADEME (Galipler Ağı)</div>
      <div class="rounds">{upper}</div></div>
    <div class="section"><div class="sechead lower">ALT KADEME (Mağluplar Ağı)</div>
      <div class="rounds">{lower}</div></div>
    <div class="section"><div class="sechead final">BÜYÜK FİNAL</div>
      <div class="rounds">{gf}</div></div>
  </div>
</div>
</body></html>"""
    return html


def main():
    event_id = int(sys.argv[1]) if len(sys.argv) > 1 else None
    if event_id is None:
        con = sqlite3.connect(str(DB_PATH))
        row = con.execute("SELECT id FROM events WHERE active=1 LIMIT 1").fetchone()
        con.close()
        if not row:
            raise SystemExit("Aktif etkinlik yok; event_id verin.")
        event_id = row[0]

    ev_name, alliances, teams, matches = load(event_id)
    if not matches:
        raise SystemExit("Playoff (final) maçı bulunamadı. Önce braketi oluşturun.")
    if len(alliances) != 6:
        print(f"UYARI: ittifak sayısı {len(alliances)} (6 beklenir).", file=sys.stderr)

    snapshot = datetime.now().strftime("%d.%m.%Y %H:%M")
    html = build_html(ev_name, alliances, teams, matches, snapshot)

    safe = "".join(ch if ch.isalnum() else "_" for ch in ev_name).strip("_")
    out = sys.argv[2] if len(sys.argv) > 2 else str(ROOT / f"{safe}_Playoff_Braketi.html")
    Path(out).write_text(html, encoding="utf-8")
    print(f"Braket olusturuldu: {out}")
    print(f"  Etkinlik: {ev_name} (id={event_id}) | ittifak: {len(alliances)} | mac: {len(matches)}")
    print("  Yazdirma: tarayicida acin -> Ctrl+P -> A4 Yatay (veya PDF olarak kaydet).")


if __name__ == "__main__":
    main()
