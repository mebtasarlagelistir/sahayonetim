"""
Robot Teftiş Kontrol Listesi Storage Modülü

Takım başına bir kayıt (`inspection_checklists`, (event_id, team_number) tekil):
- items:        {"1.1": {"status": "E"|"H"|"U"|"", "note": "..."}}   (JSON)
- measurements: {"motor_min_ohm": 1.2, ...}                          (JSON)
- result:       "in_progress" | "passed" | "failed"
- attempt:      kaçıncı teftiş (yeniden teftişte artar)
- history:      biten teftişlerin özeti (JSON liste)
- inspector, approved_by/approved_at (Baş Robot Müfettişi onayı), zaman damgaları

Madde listesi burada tutulmaz; oyun paketinden gelir (GameDefinition.inspection_checklist).
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

_COLUMNS = (
    "team_number", "items", "measurements", "result", "attempt", "history", "note",
    "inspector", "approved_by", "approved_at", "started_at", "finished_at", "updated_at",
)
_JSON_DEFAULTS = {"items": dict, "measurements": dict, "history": list}
_WRITABLE = {
    "items", "measurements", "result", "attempt", "history", "note",
    "inspector", "approved_by", "approved_at", "started_at", "finished_at",
}


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class InspectionChecklistStorage:
    """Teftiş kontrol listesi kayıtları için storage sınıfı."""

    def _ensure_inspection_checklists_table(self) -> None:
        with self._get_connection() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS inspection_checklists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id INTEGER NOT NULL,
                    team_number TEXT NOT NULL,
                    items TEXT,
                    measurements TEXT,
                    result TEXT,
                    attempt INTEGER NOT NULL DEFAULT 1,
                    history TEXT,
                    note TEXT,
                    inspector TEXT,
                    approved_by TEXT,
                    approved_at TEXT,
                    started_at TEXT,
                    finished_at TEXT,
                    updated_at TEXT,
                    FOREIGN KEY (event_id) REFERENCES events(id) ON DELETE CASCADE,
                    UNIQUE(event_id, team_number)
                )
                """
            )
            conn.commit()

    @staticmethod
    def _checklist_row_to_dict(row) -> Dict[str, Any]:
        record = dict(zip(_COLUMNS, row))
        for key, factory in _JSON_DEFAULTS.items():
            try:
                value = json.loads(record[key]) if record[key] else factory()
            except (ValueError, TypeError):
                value = factory()
            record[key] = value if isinstance(value, factory) else factory()
        record["attempt"] = record["attempt"] or 1
        record["note"] = record["note"] or ""
        return record

    def list_inspection_checklists(self, event_id: Optional[int] = None) -> Dict[str, Dict[str, Any]]:
        """Etkinliğin bütün teftiş kayıtları: {takım no: kayıt}."""
        if event_id is None:
            event_id = self.get_active_event_id()
        if event_id is None:
            return {}
        with self._get_connection() as conn:
            rows = conn.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM inspection_checklists WHERE event_id = ?",
                (event_id,),
            ).fetchall()
        return {str(row[0]): self._checklist_row_to_dict(row) for row in rows}

    def get_inspection_checklist(self, team_number: str, event_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Bir takımın teftiş kaydı; yoksa None."""
        if event_id is None:
            event_id = self.get_active_event_id()
        if event_id is None:
            return None
        with self._get_connection() as conn:
            row = conn.execute(
                f"SELECT {', '.join(_COLUMNS)} FROM inspection_checklists WHERE event_id = ? AND team_number = ?",
                (event_id, str(team_number)),
            ).fetchone()
        return self._checklist_row_to_dict(row) if row else None

    def save_inspection_checklist(self, team_number: str, event_id: Optional[int] = None, **fields: Any) -> Dict[str, Any]:
        """
        Teftiş kaydını oluşturur ya da verilen alanları günceller (upsert).

        Yalnızca verilen alanlar değişir; `updated_at` her yazmada yenilenir.
        """
        if event_id is None:
            event_id = self.get_active_event_id()
        if event_id is None:
            raise ValueError("Aktif etkinlik yok")
        unknown = set(fields) - _WRITABLE
        if unknown:
            raise ValueError(f"Bilinmeyen alan: {', '.join(sorted(unknown))}")
        team_number = str(team_number)
        values = dict(fields)
        for key in _JSON_DEFAULTS:
            if key in values:
                values[key] = json.dumps(values[key], ensure_ascii=False)
        now = _now()
        with self._get_connection() as conn:
            exists = conn.execute(
                "SELECT 1 FROM inspection_checklists WHERE event_id = ? AND team_number = ?",
                (event_id, team_number),
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO inspection_checklists (event_id, team_number, result, attempt, started_at, updated_at) "
                    "VALUES (?, ?, 'in_progress', 1, ?, ?)",
                    (event_id, team_number, now, now),
                )
            if values:
                assignments = ", ".join(f"{key} = ?" for key in values)
                conn.execute(
                    f"UPDATE inspection_checklists SET {assignments}, updated_at = ? WHERE event_id = ? AND team_number = ?",
                    (*values.values(), now, event_id, team_number),
                )
            conn.commit()
        return self.get_inspection_checklist(team_number, event_id=event_id)

    def delete_inspection_checklist(self, team_number: str, event_id: Optional[int] = None) -> None:
        """Bir takımın teftiş kaydını siler (teftiş 'başlanmadı' durumuna döner)."""
        if event_id is None:
            event_id = self.get_active_event_id()
        if event_id is None:
            return
        with self._get_connection() as conn:
            conn.execute(
                "DELETE FROM inspection_checklists WHERE event_id = ? AND team_number = ?",
                (event_id, str(team_number)),
            )
            conn.commit()

    def count_inspection_checklists(self, event_id: Optional[int] = None) -> int:
        """Etkinlikte kaç takımın teftiş kaydı var (0 ise dijital liste kullanılmıyor)."""
        if event_id is None:
            event_id = self.get_active_event_id()
        if event_id is None:
            return 0
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM inspection_checklists WHERE event_id = ?", (event_id,)
            ).fetchone()
        return int(row[0]) if row else 0

    @staticmethod
    def inspection_history_entry(record: Dict[str, Any], result: str, failed_items: List[str], user: str) -> Dict[str, Any]:
        """Biten bir teftişin geçmişe yazılacak özeti."""
        return {
            "attempt": record.get("attempt") or 1,
            "result": result,
            "failed_items": list(failed_items),
            "inspector": user,
            "finished_at": _now(),
        }
