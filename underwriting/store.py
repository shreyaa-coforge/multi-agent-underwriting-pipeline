"""CaseStore: one JSON file per case (DESIGN.md section 3)."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CaseNotFoundError(Exception):
    """No saved case record exists for the requested case_id."""


class CaseStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def save(self, case: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        path = self._path(case["case_id"])
        tmp_path = path.with_suffix(".json.tmp")
        tmp_path.write_text(json.dumps(case, indent=2))
        os.replace(tmp_path, path)

    def load(self, case_id: str) -> dict[str, Any]:
        path = self._path(case_id)
        if not path.exists():
            raise CaseNotFoundError(f"No case record for case_id {case_id!r}")
        return json.loads(path.read_text())

    def add_to_review_queue(self, case_id: str, reason: str) -> None:
        entries = self.review_queue()
        entries.append(
            {
                "case_id": case_id,
                "reason": reason,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        self.root.mkdir(parents=True, exist_ok=True)
        self._queue_path().write_text(json.dumps(entries, indent=2))

    def review_queue(self) -> list[dict[str, Any]]:
        path = self._queue_path()
        if not path.exists():
            return []
        return json.loads(path.read_text())

    def _queue_path(self) -> Path:
        return self.root / "review_queue.json"

    def _path(self, case_id: str) -> Path:
        return self.root / f"{case_id}.json"
