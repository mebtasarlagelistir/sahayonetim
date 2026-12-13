"""
Robot teftiş kontrol listesi: oyundan bağımsız değerlendirme mantığı.

Kontrol listesinin maddeleri ve ölçüm eşikleri oyun paketinden gelir
(GameDefinition.inspection_checklist). Bu modül yalnızca bir kaydı o tanıma
göre değerlendirir; veritabanı ve HTTP bilmez.

Madde durumu:
    "E"  uygun (Evet)
    "H"  uygun değil (Hayır)
    "U"  robotta yok / uygulanmaz (yalnız na_allowed maddelerde)
    ""   henüz işaretlenmedi

Sonuç:
    None           teftişe başlanmadı (hiç kayıt yok)
    "in_progress"  teftiş sürüyor
    "passed"       GEÇTİ
    "failed"       GEÇMEDİ
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

ITEM_STATUSES = ("E", "H", "U", "")
RESULT_IN_PROGRESS = "in_progress"
RESULT_PASSED = "passed"
RESULT_FAILED = "failed"


def iter_items(definition: Dict[str, Any]):
    """Tanımdaki bütün maddeleri (kategori, madde) olarak verir."""
    for category in (definition or {}).get("categories", []):
        for item in category.get("items", []):
            yield category, item


def _to_number(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(",", ".")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def clean_items(definition: Dict[str, Any], items: Any) -> Dict[str, Dict[str, str]]:
    """İstemciden gelen madde verisini tanıma göre süzer (bilinmeyen madde ve durum atılır)."""
    items = items if isinstance(items, dict) else {}
    out: Dict[str, Dict[str, str]] = {}
    for _category, item in iter_items(definition):
        raw = items.get(item["id"])
        if not isinstance(raw, dict):
            continue
        status = str(raw.get("status") or "").strip().upper()
        if status not in ITEM_STATUSES:
            status = ""
        if status == "U" and not item.get("na_allowed"):
            status = ""
        note = str(raw.get("note") or "").strip()[:500]
        if status or note:
            out[item["id"]] = {"status": status, "note": note}
    return out


def clean_measurements(definition: Dict[str, Any], measurements: Any) -> Dict[str, float]:
    """Ölçümleri sayıya çevirir; boş ve sayı olmayan değerler atılır."""
    measurements = measurements if isinstance(measurements, dict) else {}
    out: Dict[str, float] = {}
    for spec in (definition or {}).get("measurements", []):
        value = _to_number(measurements.get(spec["id"]))
        if value is None or value < 0:
            continue
        out[spec["id"]] = int(value) if spec.get("integer") else round(value, 3)
    return out


def _limit_text(spec: Dict[str, Any]) -> str:
    unit = f" {spec['unit']}" if spec.get("unit") else ""
    if "min" in spec and "max" in spec:
        return f"{spec['min']}–{spec['max']}{unit}"
    if "min" in spec:
        return f"en az {spec['min']}{unit}"
    if "max" in spec:
        return f"en fazla {spec['max']}{unit}"
    return ""


def evaluate(definition: Dict[str, Any], items: Any, measurements: Any) -> Dict[str, Any]:
    """
    Bir teftiş kaydını tanıma göre değerlendirir.

    Dönen sözlük:
        total, answered          madde sayıları
        unanswered               işaretlenmemiş madde kimlikleri
        failed_items             "H" işaretli madde kimlikleri
        violations               sınır dışı ölçümler [{id, item, label, value, limit, message}]
        conflicts                ölçümü sınır dışı olduğu hâlde "E" işaretli maddeler
        can_pass                 bütün maddeler uygun ve ölçümler sınırda
        suggested_result         "passed" | "failed" | "in_progress"
    """
    items = clean_items(definition, items)
    measurements = clean_measurements(definition, measurements)

    total = 0
    unanswered: List[str] = []
    failed: List[str] = []
    for _category, item in iter_items(definition):
        total += 1
        status = (items.get(item["id"]) or {}).get("status", "")
        if not status:
            unanswered.append(item["id"])
        elif status == "H":
            failed.append(item["id"])

    violations: List[Dict[str, Any]] = []
    for spec in (definition or {}).get("measurements", []):
        if spec["id"] not in measurements:
            continue
        value = measurements[spec["id"]]
        too_low = "min" in spec and value < spec["min"]
        too_high = "max" in spec and value > spec["max"]
        if too_low or too_high:
            limit = _limit_text(spec)
            violations.append({
                "id": spec["id"],
                "item": spec.get("item"),
                "label": spec["label"],
                "value": value,
                "limit": limit,
                "message": f"{spec['label']}: {value} (sınır: {limit})",
            })

    conflicts = sorted({
        v["item"] for v in violations
        if v.get("item") and (items.get(v["item"]) or {}).get("status") == "E"
    })

    can_pass = not unanswered and not failed and not violations
    if failed or violations:
        suggested = RESULT_FAILED
    elif can_pass:
        suggested = RESULT_PASSED
    else:
        suggested = RESULT_IN_PROGRESS

    return {
        "total": total,
        "answered": total - len(unanswered),
        "unanswered": unanswered,
        "failed_items": failed,
        "violations": violations,
        "conflicts": conflicts,
        "can_pass": can_pass,
        "suggested_result": suggested,
    }


def summarize(record: Optional[Dict[str, Any]], definition: Dict[str, Any]) -> Dict[str, Any]:
    """Liste görünümü ve maç kapısı için kısa özet (kayıt yoksa 'başlanmadı')."""
    if not record:
        return {
            "result": None, "attempt": 0, "answered": 0,
            "total": sum(1 for _ in iter_items(definition)),
            "failed_items": [], "approved": False, "approved_by": None,
            "inspector": None, "updated_at": None, "finished_at": None,
        }
    ev = evaluate(definition, record.get("items"), record.get("measurements"))
    return {
        "result": record.get("result") or RESULT_IN_PROGRESS,
        "attempt": record.get("attempt") or 1,
        "answered": ev["answered"],
        "total": ev["total"],
        "failed_items": ev["failed_items"],
        "approved": bool(record.get("approved_by")),
        "approved_by": record.get("approved_by"),
        "inspector": record.get("inspector"),
        "updated_at": record.get("updated_at"),
        "finished_at": record.get("finished_at"),
    }
