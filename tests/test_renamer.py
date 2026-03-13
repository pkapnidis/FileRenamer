import pytest
from pathlib import Path

from src.core.renamer import (
    RenameStatus,
    apply_renames,
    build_pattern,
    compute_entries,
    find_locale_subfolders,
    parse_folder_locale,
)


# ---------------------------------------------------------------------------
# build_pattern
# ---------------------------------------------------------------------------

def test_build_pattern_plain_text():
    p = build_pattern("foo", regex=False, case_sensitive=True)
    assert p.search("foobar")
    assert not p.search("FOObar")


def test_build_pattern_case_insensitive():
    p = build_pattern("foo", regex=False, case_sensitive=False)
    assert p.search("FOObar")


def test_build_pattern_regex():
    p = build_pattern(r"\d+", regex=True, case_sensitive=True)
    assert p.search("report_2023.txt")
    assert not p.search("report.txt")


def test_build_pattern_escapes_special_chars_in_plain_mode():
    p = build_pattern("(test)", regex=False, case_sensitive=True)
    assert p.search("(test)_file.txt")
    assert not p.search("test_file.txt")


# ---------------------------------------------------------------------------
# parse_folder_locale
# ---------------------------------------------------------------------------

def test_parse_folder_locale_valid():
    assert parse_folder_locale("en-US-fa-IR") == "fa"


def test_parse_folder_locale_french():
    assert parse_folder_locale("en-US-fr-IR") == "fr"


def test_parse_folder_locale_too_few_parts():
    assert parse_folder_locale("en-US-fa") is None


def test_parse_folder_locale_too_many_parts():
    assert parse_folder_locale("en-US-fa-IR-extra") is None


def test_parse_folder_locale_no_hyphens():
    assert parse_folder_locale("myFolder") is None


def test_parse_folder_locale_empty():
    assert parse_folder_locale("") is None


# ---------------------------------------------------------------------------
# find_locale_subfolders
# ---------------------------------------------------------------------------

def test_find_locale_subfolders_finds_matching(tmp_path):
    (tmp_path / "en-US-fa-IR").mkdir()
    (tmp_path / "en-US-fr-FR").mkdir()
    (tmp_path / "notes").mkdir()  # should be ignored
    result = find_locale_subfolders(tmp_path)
    assert len(result) == 2
    langs = {lang for _, lang in result}
    assert langs == {"fa", "fr"}


def test_find_locale_subfolders_ignores_files(tmp_path):
    (tmp_path / "en-US-fa-IR").mkdir()
    (tmp_path / "en-US-fr-FR.txt").touch()  # file, not folder
    result = find_locale_subfolders(tmp_path)
    assert len(result) == 1
    assert result[0][1] == "fa"


def test_find_locale_subfolders_empty_dir(tmp_path):
    assert find_locale_subfolders(tmp_path) == []


def test_find_locale_subfolders_no_matching(tmp_path):
    (tmp_path / "notes").mkdir()
    (tmp_path / "drafts").mkdir()
    assert find_locale_subfolders(tmp_path) == []


def test_find_locale_subfolders_sorted(tmp_path):
    (tmp_path / "en-US-fr-FR").mkdir()
    (tmp_path / "en-US-de-DE").mkdir()
    (tmp_path / "en-US-fa-IR").mkdir()
    result = find_locale_subfolders(tmp_path)
    names = [folder.name for folder, _ in result]
    assert names == sorted(names)


# ---------------------------------------------------------------------------
# compute_entries
# ---------------------------------------------------------------------------

@pytest.fixture
def files(tmp_path: Path) -> list[Path]:
    names = ["report_2023.txt", "report_2023_v2.txt", "notes.txt"]
    paths = []
    for name in names:
        p = tmp_path / name
        p.touch()
        paths.append(p)
    return paths


def test_compute_entries_basic_replace(files):
    entries = compute_entries(files, "2023", "2024")
    assert len(entries) == 2
    assert all(e.status == RenameStatus.OK for e in entries)
    new_names = {e.new_name for e in entries}
    assert "report_2024.txt" in new_names
    assert "report_2024_v2.txt" in new_names


def test_compute_entries_no_match(files):
    entries = compute_entries(files, "xyz", "abc")
    assert entries == []


def test_compute_entries_empty_search(files):
    entries = compute_entries(files, "", "anything")
    assert entries == []


def test_compute_entries_empty_replace_deletes_match(files):
    entries = compute_entries(files, "_2023", "")
    new_names = {e.new_name for e in entries}
    assert "report.txt" in new_names


def test_compute_entries_regex_mode(files):
    entries = compute_entries(files, r"\d{4}", "YYYY", regex=True)
    new_names = {e.new_name for e in entries}
    assert "report_YYYY.txt" in new_names
    assert "report_YYYY_v2.txt" in new_names


def test_compute_entries_case_insensitive(tmp_path):
    (tmp_path / "Report_2023.txt").touch()
    paths = [tmp_path / "Report_2023.txt"]
    entries = compute_entries(paths, "report", "summary", case_sensitive=False)
    assert len(entries) == 1
    assert entries[0].new_name == "summary_2023.txt"


def test_compute_entries_case_sensitive_no_match(tmp_path):
    (tmp_path / "Report_2023.txt").touch()
    paths = [tmp_path / "Report_2023.txt"]
    entries = compute_entries(paths, "report", "summary", case_sensitive=True)
    assert entries == []


def test_compute_entries_conflict_detection(tmp_path):
    (tmp_path / "a_2023.txt").touch()
    (tmp_path / "b_2023.txt").touch()
    paths = [tmp_path / "a_2023.txt", tmp_path / "b_2023.txt"]
    # Both would rename to "x.txt" if we strip the prefix and _2023
    entries = compute_entries(paths, r"[ab]_2023", "x", regex=True)
    assert len(entries) == 2
    assert all(e.status == RenameStatus.CONFLICT for e in entries)


def test_compute_entries_invalid_name(tmp_path):
    (tmp_path / "report.txt").touch()
    paths = [tmp_path / "report.txt"]
    # Replace "report" with a name containing invalid Windows char
    entries = compute_entries(paths, "report", "rep:ort")
    assert len(entries) == 1
    assert entries[0].status == RenameStatus.INVALID


def test_compute_entries_invalid_regex_raises(files):
    with pytest.raises(ValueError, match="Invalid regex"):
        compute_entries(files, "[unclosed", "x", regex=True)


# ---------------------------------------------------------------------------
# apply_renames
# ---------------------------------------------------------------------------

def test_apply_renames_success(tmp_path):
    original = tmp_path / "old_name.txt"
    original.touch()
    new_path = tmp_path / "new_name.txt"

    entries = compute_entries([original], "old", "new")
    assert len(entries) == 1

    result = apply_renames(entries)
    assert len(result.succeeded) == 1
    assert len(result.skipped) == 0
    assert len(result.failed) == 0
    assert new_path.exists()
    assert not original.exists()


def test_apply_renames_skips_conflicts(tmp_path):
    (tmp_path / "a_2023.txt").touch()
    (tmp_path / "b_2023.txt").touch()
    paths = [tmp_path / "a_2023.txt", tmp_path / "b_2023.txt"]
    entries = compute_entries(paths, r"[ab]_2023", "x", regex=True)

    result = apply_renames(entries)
    assert len(result.succeeded) == 0
    assert len(result.skipped) == 2
    # Original files must still exist
    assert (tmp_path / "a_2023.txt").exists()
    assert (tmp_path / "b_2023.txt").exists()


def test_apply_renames_skips_invalid(tmp_path):
    (tmp_path / "report.txt").touch()
    paths = [tmp_path / "report.txt"]
    entries = compute_entries(paths, "report", "rep:ort")

    result = apply_renames(entries)
    assert len(result.skipped) == 1
    assert (tmp_path / "report.txt").exists()


def test_apply_renames_multiple_files(tmp_path):
    for i in range(3):
        (tmp_path / f"file_{i}_old.txt").touch()
    paths = [tmp_path / f"file_{i}_old.txt" for i in range(3)]
    entries = compute_entries(paths, "old", "new")

    result = apply_renames(entries)
    assert len(result.succeeded) == 3
    for i in range(3):
        assert (tmp_path / f"file_{i}_new.txt").exists()
