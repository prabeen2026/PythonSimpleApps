# OfficeDesk for Windows

A small Python desktop office suite with three editors. It creates and opens .docx, .pptx and .xlsx files.

## Windows setup

1. Install Python 3.10 or newer from [Python for Windows](https://www.python.org/downloads/windows/). Use the standard Windows installer with the Python launcher and Tcl/Tk included. If offered, select “Add Python to PATH.”
2. Extract the entire OfficeDesk ZIP to a folder you can write to, such as Documents\OfficeDesk. Do not run the files from inside the ZIP.
3. Double-click **setup.bat**. It creates a local Python environment and installs the required packages. An internet connection is needed for this step.
4. When setup finishes, double-click **start.bat**.
5. Select Word, PowerPoint or Excel at the top. Use **File > Save** to choose a filename and location.

## Using the editors

### Word

Type in the document area. Select text and use Bold, Italic, Underline, Heading or Size to format it. Save as .docx.

### PowerPoint

Enter a slide title and text. Use Add slide, Previous, Next and Delete slide to manage slides. Save as .pptx.

### Excel

Click a cell in the grid. Enter a value in the bar above the grid and press Enter or click Apply. Double-click a cell to focus the entry bar. Use Bold cell to toggle its font weight in the saved workbook. Add sheet creates another worksheet. Save as .xlsx.

The grid displays columns A–Z and rows 1–100. Existing workbooks can contain more data outside this view. Formulas beginning with = are saved as formulas. The grid supports numeric arithmetic, cell references and SUM, AVERAGE, MIN, MAX and COUNT over ranges. Examples include =A1+B1 and =SUM(A1:A5). Unsupported formulas show #ERROR! in the grid and are retained for Excel to calculate. The saved file may need to be opened in Excel to calculate formula results.

### Files

Each tab has its own current file. File > New, Open, Save and Save as apply to the selected tab. Keyboard shortcuts are Ctrl+N, Ctrl+O, Ctrl+S and Ctrl+Shift+S. Keep backups of important files.

## Scope

OfficeDesk is a basic editor. Word import supports text paragraphs and basic character formatting. PowerPoint import extracts slide titles and text into a standard layout. Saving imported Word or PowerPoint files can discard unsupported content such as pictures, tables, custom layouts and advanced formatting. Work on copies of existing files. Excel uses openpyxl, which may not preserve every advanced workbook feature. Macros are not supported.

## Troubleshooting

- If setup says Python was not found, install Python with the launcher and Tcl/Tk, then run setup again.
- If package installation fails, check your internet connection and try setup again.
- If the app does not open, open Command Prompt in this folder and run `.venv\Scripts\python.exe officedesk.py` to see the error.
- To rebuild the local environment, close the app, delete the **.venv** folder and run setup.bat again.

To run the included formula and file-format tests, open Command Prompt in this folder and run `.venv\Scripts\python.exe -m unittest -v`. These tests do not open the desktop interface.

## Source files

- officedesk.py — desktop application
- requirements.txt — Python package dependencies
- setup.bat — one-time environment setup
- start.bat — application launcher
