# FileRenamer

A Windows desktop utility to search for files and folders by name and rename them using find & replace — with regex support and a built-in undo system.

---

## Features

- Browse and select any folder on your system
- Search file/folder names using plain text or regex
- Preview all renames before applying any changes
- Apply renames in batch with conflict detection
- Undo the last rename session at any time

---

## Tech Stack

- **Python 3.11+**
- **PyQt6** — desktop UI
- **PyInstaller** — package as a Windows `.exe`
- **pytest** — unit testing

---

## Project Structure

```
FileRenamer/
├── src/
│   ├── ui/       # PyQt6 windows, dialogs, widgets
│   ├── core/     # search, rename, regex logic
│   └── utils/    # helpers (file ops, path handling)
├── assets/       # icons, stylesheets
├── tests/        # unit tests
├── backup/       # undo/backup JSON logs
├── PRD.md        # product requirements
└── README.md
```

---

## Getting Started

### Prerequisites

```bash
pip install PyQt6
```

### Run

```bash
python src/main.py
```

### Run Tests

```bash
pytest tests/
```

### Build Windows Executable

```bash
pip install pyinstaller
pyinstaller --onefile --windowed src/main.py
```

---

## Backup & Undo

Every rename session is logged as a JSON file in the `backup/` folder. Use the "Undo Last Session" button in the app to reverse the most recent batch of renames.

---

## Roadmap

- [x] Core search & regex engine
- [x] Folder browser + file listing
- [x] Preview table with conflict detection
- [x] Apply renames with summary report
- [x] Undo / backup system
- [ ] Package as Windows `.exe`
