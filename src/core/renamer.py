import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


# Windows-invalid characters in file/folder names
_INVALID_CHARS = set('\\/:*?"<>|')

# Windows reserved device names
_RESERVED_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9",
}


class RenameStatus(str, Enum):
    OK = "ok"
    CONFLICT = "conflict"
    INVALID = "invalid"


@dataclass
class RenameEntry:
    original: Path
    new_name: str
    new_path: Path
    status: RenameStatus
    error: str = ""


@dataclass
class RenameResult:
    succeeded: list[RenameEntry] = field(default_factory=list)
    skipped: list[RenameEntry] = field(default_factory=list)
    failed: list[RenameEntry] = field(default_factory=list)


def parse_folder_locale(folder_name: str) -> str | None:
    """Extract the target language code from a folder name like 'en-US-fa-IR'.

    Expects exactly 4 segments separated by hyphens. Returns the 3rd segment
    (the target language code), or None if the folder name doesn't match.
    """
    parts = folder_name.split("-")
    if len(parts) != 4:
        return None
    return parts[2]


def find_locale_subfolders(parent: Path) -> list[tuple[Path, str]]:
    """Find direct child folders whose names match the xx-XX-xx-XX locale pattern.

    Returns a sorted list of (folder_path, target_language_code) tuples.
    Non-matching children are silently ignored.
    """
    results: list[tuple[Path, str]] = []
    for child in sorted(parent.iterdir()):
        if not child.is_dir():
            continue
        lang = parse_folder_locale(child.name)
        if lang is not None:
            results.append((child, lang))
    return results


def build_pattern(search: str, regex: bool, case_sensitive: bool) -> re.Pattern:
    """Compile the search string into a regex pattern."""
    flags = 0 if case_sensitive else re.IGNORECASE
    pattern = search if regex else re.escape(search)
    return re.compile(pattern, flags)


def _is_valid_name(name: str) -> bool:
    """Return True if name is a valid Windows file/folder name."""
    if not name or not name.strip():
        return False
    if any(c in _INVALID_CHARS for c in name):
        return False
    stem = Path(name).stem.upper()
    if stem in _RESERVED_NAMES:
        return False
    return True


def compute_entries(
    paths: list[Path],
    search: str,
    replace: str,
    regex: bool = False,
    case_sensitive: bool = False,
) -> list[RenameEntry]:
    """
    Match paths against the search pattern and compute new names.

    Returns a list of RenameEntry for every path whose name changes.
    Entries are marked OK, CONFLICT, or INVALID accordingly.
    """
    if not search:
        return []

    try:
        pattern = build_pattern(search, regex, case_sensitive)
    except re.error as exc:
        raise ValueError(f"Invalid regex: {exc}") from exc

    entries: list[RenameEntry] = []
    # Maps new_path -> index in entries, to detect conflicts
    seen: dict[Path, int] = {}

    for path in paths:
        name = path.name
        new_name, n_subs = pattern.subn(replace, name)

        if n_subs == 0 or new_name == name:
            continue  # no match or no change

        new_path = path.parent / new_name

        if not _is_valid_name(new_name):
            entry = RenameEntry(path, new_name, new_path, RenameStatus.INVALID, "Invalid name")
        elif new_path in seen:
            # Mark the earlier entry as conflict too
            earlier = entries[seen[new_path]]
            earlier.status = RenameStatus.CONFLICT
            earlier.error = "Name conflict"
            entry = RenameEntry(path, new_name, new_path, RenameStatus.CONFLICT, "Name conflict")
        else:
            entry = RenameEntry(path, new_name, new_path, RenameStatus.OK)
            seen[new_path] = len(entries)

        entries.append(entry)

    return entries


def apply_renames(entries: list[RenameEntry]) -> RenameResult:
    """Apply all OK entries. Skips CONFLICT/INVALID. Returns a RenameResult summary."""
    result = RenameResult()

    for entry in entries:
        if entry.status != RenameStatus.OK:
            result.skipped.append(entry)
            continue
        try:
            entry.original.rename(entry.new_path)
            result.succeeded.append(entry)
        except OSError as exc:
            entry.error = str(exc)
            result.failed.append(entry)

    return result
