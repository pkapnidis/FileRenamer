# PRD — Windows File & Folder Search + Rename App

## 1. Overview

A desktop utility for Windows that allows users to search for files and folders by name, preview matches, and rename them using a find & replace approach. It supports regex for advanced pattern matching and includes a backup/undo system to recover from mistakes.

---

## 2. Goals

- Allow users to find files and folders whose **names** match a search term
- Show a clear preview of all renames before any change is applied
- Support advanced pattern matching via regular expressions (regex)
- Protect users from irreversible renames with an undo system

---

## 3. Scope

### In Scope

| Feature | Description |
|---|---|
| Basic search & replace | Find a string in file/folder names and replace it with another string |
| Folder browsing UI | Visual folder picker to select the target directory |
| Preview matches | Show all name matches and the resulting new names before applying |
| Regex support | Allow regex patterns in the search field |
| Undo / backup system | Record all renames; allow full undo to restore original names |

### Out of Scope

- Searching or modifying file contents
- Windows Search bar / Shell integration
- Cloud storage or network drives
- Moving files between folders
- Batch operations beyond renaming (delete, copy, etc.)

---

## 4. Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11+ |
| UI Framework | PyQt6 |
| Packaging | PyInstaller (Windows .exe) |
| Testing | pytest |

---

## 5. Features

### 5.1 Folder Selection
- User picks a root directory via a folder browser dialog
- App lists all files and folders recursively under the selected path

### 5.2 Search
- Text input for search pattern
- Text input for replacement string
- Toggle for regex mode
- Toggle for case-sensitive matching
- Filter: files only, folders only, or both

### 5.3 Preview
- Table showing: original name → new name
- Highlights the matched portion of the name
- Conflicts or invalid names shown with a warning indicator

### 5.4 Rename
- "Apply" button executes all renames
- Skips conflicts/invalid entries automatically
- Shows a summary after completion (success / skipped / failed counts)

### 5.5 Undo / Backup
- Every rename session is logged to a JSON file in the `backup/` folder
- "Undo Last Session" reverses the most recent batch of renames
- Backup log includes: timestamp, original path, new path

---

## 6. UI Layout (High Level)

```
+-------------------------------------------------------+
|  [Select Folder]  Path: C:\Users\...                  |
+-------------------------------------------------------+
|  Search: [_____________]  Replace: [_____________]    |
|  [ ] Regex   [ ] Case Sensitive   Filter: [Both v]    |
|  [Preview]                                            |
+-------------------------------------------------------+
|  # | Original Name         | New Name                 |
|  1 | report_2023.txt       | report_2024.txt          |
|  2 | report_2023_v2.txt    | report_2024_v2.txt       |
+-------------------------------------------------------+
|  [Apply Renames]              [Undo Last Session]     |
+-------------------------------------------------------+
```

---

## 7. Error Handling

- Invalid regex → show inline error, disable Preview button
- Name conflict (two files would get the same name) → mark row in red, skip on apply
- File in use / permission denied → show error in results, continue with rest
- Empty replace field → allowed (effectively deletes the matched string)
