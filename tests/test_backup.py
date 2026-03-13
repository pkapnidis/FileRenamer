"""Tests for src/core/backup.py."""

import json
import time
from pathlib import Path

import pytest

from src.core.backup import (
    Session,
    SessionEntry,
    UndoResult,
    delete_session,
    list_sessions,
    load_session,
    save_session,
    undo_session,
)
from src.core.renamer import RenameEntry, RenameResult, RenameStatus


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_result(tmp_path: Path, pairs: list[tuple[str, str]]) -> RenameResult:
    """Build a RenameResult with succeeded entries from (original, new_name) pairs."""
    result = RenameResult()
    for original_name, new_name in pairs:
        original = tmp_path / original_name
        original.touch()
        new_path = tmp_path / new_name
        entry = RenameEntry(
            original=original,
            new_name=new_name,
            new_path=new_path,
            status=RenameStatus.OK,
        )
        result.succeeded.append(entry)
    return result


# ---------------------------------------------------------------------------
# save_session
# ---------------------------------------------------------------------------

def test_save_session_creates_file(tmp_path):
    backup_dir = tmp_path / "backup"
    result = _make_result(tmp_path, [("old.txt", "new.txt")])
    session_file = save_session(result, backup_dir=backup_dir)

    assert session_file.exists()
    assert session_file.suffix == ".json"
    assert session_file.name.startswith("session_")


def test_save_session_creates_backup_dir(tmp_path):
    backup_dir = tmp_path / "deep" / "backup"
    result = _make_result(tmp_path, [("a.txt", "b.txt")])
    save_session(result, backup_dir=backup_dir)
    assert backup_dir.is_dir()


def test_save_session_json_structure(tmp_path):
    backup_dir = tmp_path / "backup"
    result = _make_result(tmp_path, [("old.txt", "new.txt")])
    session_file = save_session(result, backup_dir=backup_dir)

    data = json.loads(session_file.read_text())
    assert "session_id" in data
    assert "timestamp" in data
    assert "entries" in data
    assert len(data["entries"]) == 1
    assert "original" in data["entries"][0]
    assert "renamed" in data["entries"][0]


def test_save_session_only_stores_succeeded(tmp_path):
    backup_dir = tmp_path / "backup"
    result = RenameResult()
    # Add a skipped entry — should NOT be stored
    skipped_entry = RenameEntry(
        original=tmp_path / "skip.txt",
        new_name="skip_new.txt",
        new_path=tmp_path / "skip_new.txt",
        status=RenameStatus.CONFLICT,
        error="conflict",
    )
    result.skipped.append(skipped_entry)

    session_file = save_session(result, backup_dir=backup_dir)
    data = json.loads(session_file.read_text())
    assert data["entries"] == []


def test_save_session_multiple_entries(tmp_path):
    backup_dir = tmp_path / "backup"
    result = _make_result(tmp_path, [("a.txt", "a_new.txt"), ("b.txt", "b_new.txt")])
    session_file = save_session(result, backup_dir=backup_dir)

    data = json.loads(session_file.read_text())
    assert len(data["entries"]) == 2


# ---------------------------------------------------------------------------
# load_session
# ---------------------------------------------------------------------------

def test_load_session_roundtrip(tmp_path):
    backup_dir = tmp_path / "backup"
    result = _make_result(tmp_path, [("orig.txt", "renamed.txt")])
    session_file = save_session(result, backup_dir=backup_dir)

    session = load_session(session_file)
    assert isinstance(session, Session)
    assert len(session.entries) == 1
    assert session.entries[0].original.endswith("orig.txt")
    assert session.entries[0].renamed.endswith("renamed.txt")


def test_load_session_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_session(tmp_path / "nonexistent.json")


def test_load_session_invalid_json(tmp_path):
    bad_file = tmp_path / "session_bad.json"
    bad_file.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(Exception):
        load_session(bad_file)


def test_load_session_missing_keys(tmp_path):
    bad_file = tmp_path / "session_bad.json"
    bad_file.write_text(json.dumps({"entries": []}), encoding="utf-8")
    with pytest.raises(ValueError):
        load_session(bad_file)


# ---------------------------------------------------------------------------
# undo_session
# ---------------------------------------------------------------------------

def test_undo_session_reverses_renames(tmp_path):
    backup_dir = tmp_path / "backup"

    # Create and rename a file
    original = tmp_path / "original.txt"
    original.touch()
    renamed = tmp_path / "renamed.txt"
    original.rename(renamed)

    # Build a result that reflects this rename
    result = RenameResult()
    result.succeeded.append(
        RenameEntry(
            original=original,
            new_name="renamed.txt",
            new_path=renamed,
            status=RenameStatus.OK,
        )
    )

    session_file = save_session(result, backup_dir=backup_dir)
    undo_result = undo_session(session_file)

    assert len(undo_result.succeeded) == 1
    assert len(undo_result.failed) == 0
    assert original.exists()
    assert not renamed.exists()


def test_undo_session_missing_renamed_file(tmp_path):
    backup_dir = tmp_path / "backup"

    # Create a session referencing a file that no longer exists
    result = RenameResult()
    result.succeeded.append(
        RenameEntry(
            original=tmp_path / "original.txt",
            new_name="ghost.txt",
            new_path=tmp_path / "ghost.txt",
            status=RenameStatus.OK,
        )
    )
    session_file = save_session(result, backup_dir=backup_dir)

    undo_result = undo_session(session_file)
    assert len(undo_result.failed) == 1
    assert "not found" in undo_result.failed[0][2].lower()


def test_undo_session_partial_failure(tmp_path):
    backup_dir = tmp_path / "backup"

    present = tmp_path / "present_renamed.txt"
    present.touch()

    result = RenameResult()
    # Entry 1: file exists — should succeed
    result.succeeded.append(
        RenameEntry(
            original=tmp_path / "present_original.txt",
            new_name="present_renamed.txt",
            new_path=present,
            status=RenameStatus.OK,
        )
    )
    # Entry 2: file missing — should fail
    result.succeeded.append(
        RenameEntry(
            original=tmp_path / "ghost_original.txt",
            new_name="ghost_renamed.txt",
            new_path=tmp_path / "ghost_renamed.txt",
            status=RenameStatus.OK,
        )
    )

    session_file = save_session(result, backup_dir=backup_dir)
    undo_result = undo_session(session_file)

    assert len(undo_result.succeeded) == 1
    assert len(undo_result.failed) == 1


# ---------------------------------------------------------------------------
# list_sessions
# ---------------------------------------------------------------------------

def test_list_sessions_empty_dir(tmp_path):
    assert list_sessions(tmp_path / "no_backup") == []


def test_list_sessions_returns_all(tmp_path):
    backup_dir = tmp_path / "backup"
    for i in range(3):
        result = _make_result(tmp_path, [(f"file{i}.txt", f"file{i}_new.txt")])
        save_session(result, backup_dir=backup_dir)
        time.sleep(0.01)  # ensure distinct mtimes

    sessions = list_sessions(backup_dir)
    assert len(sessions) == 3


def test_list_sessions_newest_first(tmp_path):
    backup_dir = tmp_path / "backup"
    files = []
    for i in range(3):
        result = _make_result(tmp_path, [(f"x{i}.txt", f"x{i}_new.txt")])
        f = save_session(result, backup_dir=backup_dir)
        files.append(f)
        time.sleep(0.02)

    sessions = list_sessions(backup_dir)
    # Newest should be last file saved
    assert sessions[0] == files[-1]


# ---------------------------------------------------------------------------
# delete_session
# ---------------------------------------------------------------------------

def test_delete_session_removes_file(tmp_path):
    backup_dir = tmp_path / "backup"
    result = _make_result(tmp_path, [("a.txt", "b.txt")])
    session_file = save_session(result, backup_dir=backup_dir)

    delete_session(session_file)
    assert not session_file.exists()


def test_delete_session_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        delete_session(tmp_path / "nonexistent.json")
