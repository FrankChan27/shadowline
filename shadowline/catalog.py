from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path


def catalog_path() -> Path:
    return Path(__file__).resolve().parents[1] / "catalog.json"


@lru_cache(maxsize=1)
def load_catalog() -> dict:
    return json.loads(catalog_path().read_text(encoding="utf-8"))


def by_id(items: list[dict], item_id: str) -> dict:
    for item in items:
        if item["id"] == item_id:
            return item
    known = ", ".join(item["id"] for item in items)
    raise KeyError(f"unknown id {item_id!r}; known: {known}")
