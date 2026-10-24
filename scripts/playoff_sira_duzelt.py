"""
Playoff Çizelge Sıra (match_number) Onarımı - 6 İttifak Çift Eleme

Sorun: Çift eleme braketi round'a göre gruplu üretildiğinden (Üst/Alt/Final),
M7 (üst kademe finali) flatten sırasında M5/M6'dan önce gelir. Eski kayıtlarda
maçlar bu sırayla artan match_number ile kaydedildiği için çizelge sırası bracket
etiketinden kayar:

    M7 -> sıra 5,  M5 -> sıra 6,  M6 -> sıra 7   (M1-M4 ve M8-M11 tesadüfen doğru)

Bu script mevcut bir etkinliğin final (playoff) maçlarının match_number'ını,
notes içindeki bracket etiketiyle (M<n>) hizalar. Skorları/sonuçları DEĞİŞTİRMEZ;
yalnızca match_number alanını günceller. Idempotenttir (zaten doğruysa dokunmaz).

Kod tarafındaki kök neden routes/match_schedule.py içinde düzeltildi; bu script
yalnızca DÜZELTMEDEN ÖNCE üretilmiş, devam eden braketler içindir.

Kullanım:
    python scripts/playoff_sira_duzelt.py [event_id]            # ÖNİZLEME (hiçbir şey yazmaz)
    python scripts/playoff_sira_duzelt.py [event_id] --apply    # değişiklikleri uygular

event_id verilmezse aktif etkinlik (events.active=1) kullanılır.
"""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "src" / "resources" / "data.db"

# Windows konsolu (cp1252) Türkçe karakterleri basamayabilir; UTF-8'e zorla.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def label_of(notes: str) -> str | None:
    """notes içinden 'label=M7' -> 'M7' çıkarır."""
    if not notes:
        return None
    m = re.search(r"label=(M\d+)", notes)
    return m.group(1) if m else None


def main() -> None:
    args = [a for a in sys.argv[1:]]
    apply = "--apply" in args
    args = [a for a in args if not a.startswith("--")]
    event_id = int(args[0]) if args else None

    con = sqlite3.connect(str(DB_PATH))
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    if event_id is None:
        row = cur.execute("SELECT id, name FROM events WHERE active=1 LIMIT 1").fetchone()
        if not row:
            raise SystemExit("Aktif etkinlik yok; event_id verin.")
        event_id = row["id"]
        ev_name = row["name"]
    else:
        row = cur.execute("SELECT name FROM events WHERE id=?", (event_id,)).fetchone()
        if not row:
            raise SystemExit(f"Etkinlik bulunamadi: {event_id}")
        ev_name = row["name"]

    rows = cur.execute(
        """SELECT id, match_number, notes
             FROM match_schedule
            WHERE event_id=? AND match_type='final'
            ORDER BY match_number""",
        (event_id,),
    ).fetchall()

    if not rows:
        raise SystemExit(f"Etkinlikte playoff (final) maçı yok: {ev_name} (id={event_id})")

    print(f"Etkinlik: {ev_name} (id={event_id}) — {len(rows)} playoff maçı\n")
    print(f"{'Etiket':<8}{'Mevcut sıra':<14}{'Doğru sıra':<12}{'Durum'}")
    print("-" * 48)

    fixes = []  # (match_id, label, old, new)
    skipped_no_label = 0
    for r in rows:
        label = label_of(r["notes"] or "")
        if not label:
            skipped_no_label += 1
            print(f"{'(?)':<8}{str(r['match_number']):<14}{'-':<12}etiket yok, atlandı")
            continue
        target = int(label[1:])
        cur_num = r["match_number"]
        if cur_num == target:
            print(f"{label:<8}{str(cur_num):<14}{str(target):<12}OK")
        else:
            print(f"{label:<8}{str(cur_num):<14}{str(target):<12}>> DÜZELTİLECEK")
            fixes.append((r["id"], label, cur_num, target))

    print()
    if skipped_no_label:
        print(f"Uyarı: {skipped_no_label} maçta bracket etiketi yok (çift eleme değil?).")

    if not fixes:
        print("Tüm sıra numaraları zaten doğru. Yapılacak işlem yok.")
        return

    if not apply:
        print(f"{len(fixes)} maç düzeltilecek. ÖNİZLEME modu — hiçbir şey yazılmadı.")
        print("Uygulamak için: python scripts/playoff_sira_duzelt.py "
              f"{event_id} --apply")
        return

    # Uygula: önce çakışmayı önlemek için tüm hedefleri geçici negatif değere taşı,
    # sonra gerçek hedefe yaz (aynı event içinde geçici aynı-numara olmasın diye).
    for match_id, _label, _old, _new in fixes:
        cur.execute(
            "UPDATE match_schedule SET match_number = ? WHERE id = ?",
            (-match_id, match_id),
        )
    for match_id, _label, _old, new in fixes:
        cur.execute(
            "UPDATE match_schedule SET match_number = ? WHERE id = ?",
            (new, match_id),
        )
    con.commit()
    print(f"{len(fixes)} maç güncellendi. Çizelge sırası bracket etiketiyle hizalandı.")
    print("Not: Skorlar/sonuçlar değiştirilmedi.")


if __name__ == "__main__":
    main()
