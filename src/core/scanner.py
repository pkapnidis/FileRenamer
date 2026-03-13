from enum import Enum
from pathlib import Path


class FilterMode(str, Enum):
    FILES = "files"
    FOLDERS = "folders"
    BOTH = "both"


def scan(root: Path, filter_mode: FilterMode = FilterMode.BOTH) -> list[Path]:
    """Recursively scan root and return paths matching the filter."""
    results = []
    for item in sorted(root.rglob("*")):
        if filter_mode == FilterMode.FILES and not item.is_file():
            continue
        if filter_mode == FilterMode.FOLDERS and not item.is_dir():
            continue
        results.append(item)
    return results
