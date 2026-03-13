"""Backup and undo system for FileRenamer.

Each rename operation is saved as a JSON session file under *backup_dir*.
Sessions can be listed, inspected, and fully reversed (undone).
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from .renamer import RenameEntry, RenameResult

# When running as a PyInstaller bundle use %APPDATA%\FileRenamer\backup so the
# app can write session files next to user data rather than inside the bundle.
# During normal development fall back to the repo-local backup/ folder.
if getattr(sys, "frozen", False):
    DEFAULT_BACKUP_DIR = Path(os.environ.get("APPDATA", Path.home())) / "FileRenamer" / "backup"
else:
    DEFAULT_BACKUP_DIR = Path(__file__).parent.parent.parent / "backup"


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class SessionEntry:
    """A single rename pair stored inside a session."""

    original: str  # absolute path string before rename
    renamed: str   # absolute path string after rename


@dataclass
class Session:
    """A complete rename session written to disk as JSON."""

    session_id: str
    timestamp: str  # ISO-8601
    entries: list[SessionEntry] = field(default_factory=list)


@dataclass
class UndoResult:
    """Summary returned by :func:`undo_session`."""

    succeeded: list[tuple[Path, Path]] = field(default_factory=list)
    """(renamed_path → original_path) pairs that were reversed successfully."""

    failed: list[tuple[Path, Path, str]] = field(default_factory=list)
    """(renamed_path, original_path, error_message) triples that could not be reversed."""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def save_session(
    result: RenameResult,
    backup_dir: Path = DEFAULT_BACKUP_DIR,
) -> Path:
    """Persist a rename session to a JSON file in *backup_dir*.

    Only *succeeded* entries from *result* are stored (skipped/failed renames
    have nothing to undo).

    Args:
        result: The :class:`~renamer.RenameResult` returned by
            :func:`~renamer.apply_renames`.
        backup_dir: Directory in which to create the session file.
            Created automatically if it does not exist.

    Returns:
        Path to the newly created session file.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now()
    session_id = now.strftime("%Y%m%d_%H%M%S_%f")
    session = Session(
        session_id=session_id,
        timestamp=now.isoformat(),
        entries=[
            SessionEntry(
                original=str(entry.original),
                renamed=str(entry.new_path),
            )
            for entry in result.succeeded
        ],
    )

    session_file = backup_dir / f"session_{session_id}.json"
    session_file.write_text(
        json.dumps(_session_to_dict(session), indent=2),
        encoding="utf-8",
    )
    return session_file


def load_session(session_file: Path) -> Session:
    """Load and parse a session JSON file.

    Args:
        session_file: Path to a session file previously written by
            :func:`save_session`.

    Returns:
        Parsed :class:`Session` instance.

    Raises:
        FileNotFoundError: If *session_file* does not exist.
        ValueError: If the file cannot be parsed as a valid session.
    """
    if not session_file.exists():
        raise FileNotFoundError(f"Session file not found: {session_file}")

    try:
        data = json.loads(session_file.read_text(encoding="utf-8"))
        entries = [SessionEntry(**e) for e in data.get("entries", [])]
        return Session(
            session_id=data["session_id"],
            timestamp=data["timestamp"],
            entries=entries,
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid session file {session_file}: {exc}") from exc


def undo_session(session_file: Path) -> UndoResult:
    """Reverse all renames recorded in *session_file*.

    Each rename is inverted: ``renamed → original``. Missing files are
    reported in :attr:`UndoResult.failed` without aborting the rest.

    Args:
        session_file: Path to the session file to undo.

    Returns:
        :class:`UndoResult` summarising what was reversed.
    """
    session = load_session(session_file)
    result = UndoResult()

    for entry in session.entries:
        renamed = Path(entry.renamed)
        original = Path(entry.original)

        if not renamed.exists():
            result.failed.append((renamed, original, "File not found"))
            continue

        try:
            renamed.rename(original)
            result.succeeded.append((renamed, original))
        except OSError as exc:
            result.failed.append((renamed, original, str(exc)))

    return result


def list_sessions(backup_dir: Path = DEFAULT_BACKUP_DIR) -> list[Path]:
    """Return all session files in *backup_dir*, newest first.

    Args:
        backup_dir: Directory to search for session files.

    Returns:
        List of :class:`pathlib.Path` objects sorted by modification time
        (most recent first). Returns an empty list if *backup_dir* does not
        exist.
    """
    if not backup_dir.is_dir():
        return []
    files = sorted(
        backup_dir.glob("session_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return files


def delete_session(session_file: Path) -> None:
    """Delete a session file from disk.

    Args:
        session_file: Path to the session file to remove.

    Raises:
        FileNotFoundError: If the file does not exist.
    """
    if not session_file.exists():
        raise FileNotFoundError(f"Session file not found: {session_file}")
    session_file.unlink()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _session_to_dict(session: Session) -> dict:
    """Serialise a Session to a plain dict for JSON output."""
    return {
        "session_id": session.session_id,
        "timestamp": session.timestamp,
        "entries": [asdict(e) for e in session.entries],
    }
