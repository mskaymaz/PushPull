# Python Environment Guidelines

## Python Paths
- **Shared Ecosystem Virtual Environment (Desktop / PySide6):** `D:\Code\_envs\pyside6\Scripts\python.exe`
- **System Python (fallback):** `C:\Users\MSK\AppData\Local\Programs\Python\Python313\python.exe` (or `python`)

## Execution Rules
1. Always use the shared virtual environment (`D:\Code\_envs\pyside6\Scripts\python.exe` and `D:\Code\_envs\pyside6\Scripts\pip.exe`) when executing Python scripts, running `PyInstaller`, or installing dependencies for desktop apps.
2. Do **NOT** create per-repo `.venv` or `*-deps` dependency folders inside project workspaces.
3. Do **NOT** ask the user for the Python path or run diagnostic searches for Python paths—use the defined shared virtual environment directly.
