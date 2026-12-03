"""CaseStore: one JSON file per case (DESIGN.md section 3)."""

from pathlib import Path
from typing import Any


class CaseStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    def save(self, case: dict[str, Any]) -> None:
        raise NotImplementedError

    def load(self, case_id: str) -> dict[str, Any]:
        raise NotImplementedError
