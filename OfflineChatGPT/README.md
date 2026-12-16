# Local AI Chat for Windows

A simple ChatGPT-style desktop chat window that uses an AI model stored and run on your own PC. Python connects only to Ollama at `http://127.0.0.1:11434`; the app does not call a cloud AI service or need an API key.

## What you need

- Windows 10 or 11
- Python 3.10 or newer, with **tcl/tk and the Python launcher** included (the standard Windows installer includes these)
- Ollama for Windows
- A few GB of disk space for the model

The example model, `qwen3:4b`, is about 2.5 GB to download. It will use additional memory while running. A smaller computer may respond slowly; a larger model generally needs more RAM. Model quality and speed depend on your computer.

## First-time setup (internet needed)

1. Install Python from [python.org/downloads/windows](https://www.python.org/downloads/windows/). In the installer, select **Add python.exe to PATH**. Leave Tcl/Tk and the Python Launcher selected.
2. Install Ollama from [ollama.com/download/windows](https://ollama.com/download/windows). Finish installation and allow Ollama to run in the background.
3. Open **PowerShell** and check that the commands are available:

   ```powershell
   py --version
   ollama --version
   ```

4. Download a local model:

   ```powershell
   ollama pull qwen3:4b
   ```

   Wait for the download to finish. For less capable PCs you can use `ollama pull qwen3:1.7b` instead; for more capable PCs, `ollama pull qwen3:8b` is an option. To see downloaded models, run `ollama list`.
5. Extract this project folder somewhere convenient, for example `C:\LocalAI\OfflineChatGPT`.
6. Double-click `run.bat`. If Windows asks, allow Python to run. The app should open and show “Connected” near the model selector.
7. Pick the downloaded model from the **Model** list, type a question, and press **Send**. Use **Ctrl+Enter** to send while typing. **New chat** clears the conversation; **Export chat** saves the current exchange to a text file you choose.

## Using it without internet

Do the Python, Ollama, and model installation steps above while online. After the model finishes downloading, disconnect from the internet and open `run.bat`. Ollama and this app run on your own computer and can chat offline. Keep Ollama running in the background while using the app.

No Python packages need to be installed. The app uses Python's standard library. You can also start it from PowerShell inside this folder with:

```powershell
py app.py
```

## Troubleshooting

- **“Ollama is offline”**: Start the Ollama app from the Windows Start menu, wait a few seconds, then click **Refresh models**.
- **No models downloaded**: In PowerShell, run `ollama pull qwen3:4b`, wait for completion, and click **Refresh models**.
- **Model not found**: Make sure the selected model name appears in `ollama list`. The app can only use models already on this PC.
- **`py` is not recognized**: Re-run the Python installer and select the Python Launcher and **Add python.exe to PATH**, then reopen PowerShell.
- **Slow responses or memory errors**: Try `qwen3:1.7b` for lower memory use, or close other applications. Running AI locally depends on your RAM and processor/GPU.
- **Port connection error**: Ollama normally serves its local API at `127.0.0.1:11434`. Restart the Ollama app and try again.

## Project files

- `app.py` — complete Python GUI and local Ollama API client
- `run.bat` — Windows launcher
- `requirements.txt` — notes that there are no third-party Python packages

This is a small personal chat client, not a full hosted ChatGPT service. It does not include account syncing, web search, or cloud access. The model answers using what it learned during training and the messages in the current conversation.
