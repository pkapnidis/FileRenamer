import pytest
from pathlib import Path

from src.core.scanner import scan, FilterMode


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """
    tmp_path/
    ├── file_a.txt
    ├── file_b.txt
    ├── sub/
    │   ├── file_c.txt
    │   └── nested/
    │       └── file_d.txt
    └── empty_dir/
    """
    (tmp_path / "file_a.txt").touch()
    (tmp_path / "file_b.txt").touch()
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "file_c.txt").touch()
    nested = sub / "nested"
    nested.mkdir()
    (nested / "file_d.txt").touch()
    (tmp_path / "empty_dir").mkdir()
    return tmp_path


def test_scan_both_returns_files_and_folders(tree):
    results = scan(tree, FilterMode.BOTH)
    names = {p.name for p in results}
    assert "file_a.txt" in names
    assert "file_b.txt" in names
    assert "file_c.txt" in names
    assert "file_d.txt" in names
    assert "sub" in names
    assert "nested" in names
    assert "empty_dir" in names


def test_scan_files_only(tree):
    results = scan(tree, FilterMode.FILES)
    assert all(p.is_file() for p in results)
    names = {p.name for p in results}
    assert "file_a.txt" in names
    assert "file_d.txt" in names
    assert "sub" not in names
    assert "empty_dir" not in names


def test_scan_folders_only(tree):
    results = scan(tree, FilterMode.FOLDERS)
    assert all(p.is_dir() for p in results)
    names = {p.name for p in results}
    assert "sub" in names
    assert "nested" in names
    assert "empty_dir" in names
    assert "file_a.txt" not in names


def test_scan_is_recursive(tree):
    results = scan(tree, FilterMode.FILES)
    names = {p.name for p in results}
    assert "file_d.txt" in names  # deeply nested


def test_scan_empty_dir(tmp_path):
    results = scan(tmp_path, FilterMode.BOTH)
    assert results == []


def test_scan_results_are_sorted(tree):
    results = scan(tree, FilterMode.FILES)
    paths = [str(p) for p in results]
    assert paths == sorted(paths)
