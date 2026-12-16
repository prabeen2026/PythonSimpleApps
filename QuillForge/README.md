# QuillForge

QuillForge is a lightweight Windows text editor written in Python. It offers a familiar tabbed editing workflow, line numbers, Python syntax colors, find/replace, and keyboard shortcuts. It uses Tkinter from Python's standard library, so it needs no pip packages.

## Windows setup

1. Install Python 3.10 or newer from [python.org](https://www.python.org/downloads/windows/). In the installer, enable **Add python.exe to PATH** and keep **tcl/tk and IDLE** and **Python Launcher** selected.
2. Extract the `QuillForge` folder to a location you can write to, such as `C:\Tools\QuillForge`.
3. Open PowerShell and confirm Python is available:

   ```powershell
   py --version
   ```

4. Double-click `run.bat` to start the editor. Or start it from PowerShell:

   ```powershell
   cd C:\Tools\QuillForge
   py app.py
   ```

## Using QuillForge

- **File > New/Open/Save/Save As** or Ctrl+N, Ctrl+O, Ctrl+S, Ctrl+Shift+S.
- Open multiple files to work in tabs. Ctrl+W closes the selected tab.
- Ctrl+F searches the current document; Ctrl+H replaces matching text.
- Python keywords, strings, and comments receive basic syntax colors.
- Use the bottom status area to see save and search results.

## Project files

- `app.py` — complete application source
- `run.bat` — Windows launcher

QuillForge is an original, compact editor inspired by common code-editor workflows. Its syntax coloring is intentionally basic and currently targets Python.
