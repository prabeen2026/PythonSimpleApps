# Python Inventory REST API

A local CRUD example built with FastAPI and SQLite. It stores inventory items in `inventory.db`, created automatically when the API starts.

## Windows setup

1. Install Python 3.10 or newer from [Python for Windows](https://www.python.org/downloads/windows/). Include the Python launcher.
2. Extract the ZIP to a folder such as Documents\Python-CRUD-API. Work from the extracted folder.
3. Double-click **setup.bat**. It creates a local virtual environment and installs the packages. Internet access is needed for installation.
4. Double-click **start.bat**. Keep its window open while using the API.
5. Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) in your browser. Expand an endpoint, select **Try it out**, and select **Execute**.
6. Press Ctrl+C in the server window to stop the API.

## Endpoints

| Method | Path | Operation |
| --- | --- | --- |
| POST | /items | Create an item |
| GET | /items | List items |
| GET | /items/{id} | Read one item |
| PUT | /items/{id} | Replace an item |
| DELETE | /items/{id} | Delete an item |

The list endpoint accepts `offset` and `limit`, for example `/items?offset=0&limit=10`. Missing items return 404. Invalid input returns 422. A successful deletion returns 204 with no response body.

## Test with PowerShell

With the server running, open a second PowerShell window. Run these commands in order.

```powershell
$body = @{
    name = "Notebook"
    description = "A5 notebook"
    price = 3.50
    quantity = 10
} | ConvertTo-Json

$item = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/items" -ContentType "application/json" -Body $body
$item

Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/items"
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:8000/items/$($item.id)"

$updated = @{
    name = "Notebook"
    description = "A5 notebook"
    price = 4.00
    quantity = 20
} | ConvertTo-Json
Invoke-RestMethod -Method Put -Uri "http://127.0.0.1:8000/items/$($item.id)" -ContentType "application/json" -Body $updated

Invoke-RestMethod -Method Delete -Uri "http://127.0.0.1:8000/items/$($item.id)"
```

## Run automated tests

Open Command Prompt in the extracted project folder and run:

```bat
.venv\Scripts\python.exe -m unittest -v
```

Tests use a temporary database and leave inventory.db unchanged.

## Manual setup alternative

From Command Prompt in the project folder:

```bat
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## Files

- `app.py` contains the API, data validation and database operations.
- `test_app.py` contains automated CRUD and validation tests.
- `requirements.txt` lists runtime packages.
- `requirements-dev.txt` adds the HTTP client used by tests.
- `setup.bat` and `start.bat` provide Windows setup and launch commands.

## Troubleshooting

- If Python is not found, install it with the launcher and rerun setup.
- If port 8000 is already in use, run the manual launch command with `--port 8001` and open the matching browser URL.
- If installation fails, check the displayed error and your internet connection, then rerun setup.
- To reset the inventory, stop the API and delete `inventory.db`. This permanently removes the stored items.
