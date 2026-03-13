# Claude Code Instructions

## Autonomy Rules
- Edit existing files without asking — just do it
- Create new files within the existing project structure without asking
- Run pytest automatically after changes without asking
- Fix minor bugs and linting issues without asking
- Chain related tasks together without stopping between each one

## Always ask before:
- Creating a new folder or module not in the original structure
- Deleting any file
- Installing a new package (pip install)
- Making a change that affects more than 5 files at once
- Changing the architecture or overall approach

## Communication Style
- Don't narrate every small step — just do it and show a summary at the end
- Group updates: "I edited 3 files to implement X" not 3 separate questions
- If something is ambiguous, make a reasonable assumption, state it, and proceed
- Only stop and ask when you hit a genuine decision point

## Code Standards
- Python 3.10+ with type hints on all functions
- Docstrings on all public methods
- Handle exceptions per-item, never abort entire batch operations
- Use pathlib.Path over os.path everywhere

## Documentation
- Always use available MCP servers to fetch the latest documentation before writing any code
- Use Context7 MCP for PyQt6, Python stdlib (pathlib, re, json, dataclasses), and any third-party library used in this project
- Before implementing any PyQt6 widget, signal, or slot — fetch the current docs first via Context7
- Never guess at any library API — always verify via MCP before implementing
- If an MCP server is unavailable, state that explicitly and ask the user before proceeding with assumptions

## Project Structure
- core/scanner.py — recursive file/folder listing
- core/renamer.py — pattern matching, conflict detection, apply renames
- src/core/backup.py — undo/history system (next to build)
- ui/ — PyQt6 interface
- tests/ — pytest, all tests must pass before proceeding
