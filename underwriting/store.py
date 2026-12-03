"""CaseStore: one JSON file per case (DESIGN.md section 3)."""

import json
import os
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
        raise NotImplementedError

    def review_queue(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    def _path(self, case_id: str) -> Path:
        return self.root / f"{case_id}.json"
