# Contact Address Book (Windows)

A small desktop contact manager built with Python's included Tkinter GUI toolkit and SQLite. It supports adding, editing, deleting, and searching contacts. Data stays on this computer in `contacts.db`.

## Requirements

- Windows 10 or 11
- Python 3.10 or newer. During installation from python.org, select **Add python.exe to PATH**.

## Setup and run

1. Extract/copy this folder to a location where you want to keep the app and its data.
2. Open the folder in File Explorer.
3. Click the address bar, type `powershell`, and press Enter.
4. Check Python is available:
   ```powershell
   py --version
   ```
   If that command is unavailable, install Python from https://www.python.org/downloads/windows/ and enable **Add python.exe to PATH**, then reopen PowerShell.
5. Start the app:
   ```powershell
   py address_book.py
   ```
6. Add contacts using **Add new**, fill in the required first name, then click **Save contact**. Select a contact to edit or delete it. Type in Search to filter the list.

No third-party packages or internet connection are needed after Python is installed.

## Data and backup

`contacts.db` is created beside `address_book.py` the first time the app starts. To back up your contacts, close the app and copy that file to a safe location. To move the app, close it and move the whole folder, including `contacts.db`.

## Troubleshooting

- **`py` is not recognized:** install/reinstall Python and enable PATH, then open a new PowerShell window.
- **Window does not appear:** run `py address_book.py` from PowerShell to see any error message.
- **Reset all contacts:** close the app and delete `contacts.db`. This permanently removes the saved contacts.
