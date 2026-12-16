"""A small offline desktop chat client for a local Ollama model."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime


OLLAMA_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen3:4b"
SYSTEM_PROMPT = (
    "You are a helpful, clear assistant. Give accurate answers, explain uncertainty, "
    "and ask a short follow-up question when the request is ambiguous."
)


def ollama_request(path: str, payload: dict | None = None, timeout: int = 300) -> dict:
    """Make a request to the local Ollama service (never a remote service)."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        OLLAMA_URL + path,
        data=data,
        headers={"Content-Type": "application/json"},
        method="GET" if payload is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


class OfflineChatApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Local AI Chat")
        self.root.geometry("920x720")
        self.root.minsize(650, 500)
        self.root.configure(bg="#f4f6f8")
        self.messages: list[dict[str, str]] = []
        self.busy = False

        self._configure_styles()
        self._build_ui()
        self._refresh_models()
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)

    def _configure_styles(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            pass
        style.configure("TFrame", background="#f4f6f8")
        style.configure("Header.TLabel", background="#f4f6f8", foreground="#17212b", font=("Segoe UI", 18, "bold"))
        style.configure("Sub.TLabel", background="#f4f6f8", foreground="#5b6570", font=("Segoe UI", 9))
        style.configure("TButton", font=("Segoe UI", 10), padding=(10, 6))
        style.configure("Send.TButton", font=("Segoe UI", 10, "bold"), padding=(16, 8))

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=18)
        outer.pack(fill="both", expand=True)

        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 12))
        title_box = ttk.Frame(header)
        title_box.pack(side="left", fill="x", expand=True)
        ttk.Label(title_box, text="Local AI Chat", style="Header.TLabel").pack(anchor="w")
        ttk.Label(title_box, text="Private chat powered by a model running on this PC", style="Sub.TLabel").pack(anchor="w", pady=(3, 0))
        ttk.Button(header, text="New chat", command=self.new_chat).pack(side="right", padx=(8, 0))
        ttk.Button(header, text="Export chat", command=self.export_chat).pack(side="right")

        model_row = ttk.Frame(outer)
        model_row.pack(fill="x", pady=(0, 10))
        ttk.Label(model_row, text="Model:").pack(side="left", padx=(0, 8))
        self.model_var = tk.StringVar(value=DEFAULT_MODEL)
        self.model_box = ttk.Combobox(model_row, textvariable=self.model_var, width=28)
        self.model_box.pack(side="left")
        ttk.Button(model_row, text="Refresh models", command=self._refresh_models).pack(side="left", padx=8)
        self.status_var = tk.StringVar(value="Checking local Ollama…")
        ttk.Label(model_row, textvariable=self.status_var, style="Sub.TLabel").pack(side="right")

        chat_frame = ttk.Frame(outer)
        chat_frame.pack(fill="both", expand=True)
        self.chat = tk.Text(
            chat_frame, wrap="word", state="disabled", padx=16, pady=14,
            font=("Segoe UI", 11), bg="white", fg="#17212b",
            relief="flat", borderwidth=0, spacing1=3, spacing3=8,
        )
        scrollbar = ttk.Scrollbar(chat_frame, orient="vertical", command=self.chat.yview)
        self.chat.configure(yscrollcommand=scrollbar.set)
        self.chat.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        self.chat.tag_configure("user", foreground="#1458a6", font=("Segoe UI", 10, "bold"), spacing1=10)
        self.chat.tag_configure("assistant", foreground="#176b45", font=("Segoe UI", 10, "bold"), spacing1=10)
        self.chat.tag_configure("body", foreground="#17212b", font=("Segoe UI", 11), lmargin1=8, lmargin2=8, rmargin=8, spacing3=12)
        self.chat.tag_configure("notice", foreground="#75808a", font=("Segoe UI", 9, "italic"))
        self._append_notice("Ready when you are. Choose a model and type a message below.")

        composer = ttk.Frame(outer)
        composer.pack(fill="x", pady=(12, 0))
        self.input = tk.Text(composer, height=4, wrap="word", font=("Segoe UI", 11), padx=10, pady=9, relief="solid", borderwidth=1)
        self.input.pack(side="left", fill="both", expand=True)
        self.input.bind("<Control-Return>", self._send_shortcut)
        self.send_button = ttk.Button(composer, text="Send", style="Send.TButton", command=self.send_message)
        self.send_button.pack(side="left", padx=(10, 0), anchor="s")
        ttk.Label(outer, text="Enter a new line freely · Ctrl+Enter to send · Runs locally after setup", style="Sub.TLabel").pack(anchor="w", pady=(6, 0))
        self.input.focus_set()

    def _write(self, speaker: str, text: str) -> None:
        self.chat.configure(state="normal")
        self.chat.insert("end", f"{speaker}\n", "user" if speaker == "You" else "assistant")
        self.chat.insert("end", text.rstrip() + "\n\n", "body")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _append_notice(self, text: str) -> None:
        self.chat.configure(state="normal")
        self.chat.insert("end", text + "\n\n", "notice")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _refresh_models(self) -> None:
        self.status_var.set("Checking local Ollama…")

        def worker() -> None:
            try:
                result = ollama_request("/api/tags", timeout=5)
                names = [item.get("name", "") for item in result.get("models", []) if item.get("name")]
                self.root.after(0, lambda: self._models_loaded(names))
            except Exception:
                self.root.after(0, lambda: self.status_var.set("Ollama is offline — start Ollama to chat"))

        threading.Thread(target=worker, daemon=True).start()

    def _models_loaded(self, names: list[str]) -> None:
        self.model_box["values"] = names
        if names and self.model_var.get() not in names:
            self.model_var.set(names[0])
        if names:
            self.status_var.set(f"Connected · {len(names)} local model(s)")
        else:
            self.status_var.set("Ollama is running · no models downloaded")

    def _send_shortcut(self, _event: tk.Event) -> str:
        self.send_message()
        return "break"

    def send_message(self) -> None:
        if self.busy:
            return
        prompt = self.input.get("1.0", "end").strip()
        model = self.model_var.get().strip()
        if not prompt:
            return
        if not model:
            messagebox.showinfo("Choose a model", "Choose or enter a model that is already downloaded in Ollama.")
            return
        self.input.delete("1.0", "end")
        self._write("You", prompt)
        self.messages.append({"role": "user", "content": prompt})
        self.busy = True
        self.send_button.configure(state="disabled")
        self.status_var.set(f"Thinking with {model}…")

        def worker() -> None:
            try:
                result = ollama_request("/api/chat", {
                    "model": model,
                    "messages": [{"role": "system", "content": SYSTEM_PROMPT}, *self.messages],
                    "stream": False,
                })
                answer = result.get("message", {}).get("content", "").strip()
                if not answer:
                    raise RuntimeError("The model returned an empty response.")
                self.root.after(0, lambda: self._answer_ready(model, answer))
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", errors="replace")
                self.root.after(0, lambda: self._chat_error(f"Ollama error ({exc.code}): {detail}"))
            except Exception as exc:
                self.root.after(0, lambda: self._chat_error(f"Could not reach the local model. Make sure Ollama is running and the model is downloaded.\n\nDetails: {exc}"))

        threading.Thread(target=worker, daemon=True).start()

    def _answer_ready(self, model: str, answer: str) -> None:
        self.messages.append({"role": "assistant", "content": answer})
        self._write("Assistant", answer)
        self.busy = False
        self.send_button.configure(state="normal")
        self.status_var.set(f"Connected · {model}")
        self.input.focus_set()

    def _chat_error(self, detail: str) -> None:
        self._append_notice(detail)
        # Keep the user message so they can retry without losing the context.
        self.busy = False
        self.send_button.configure(state="normal")
        self.status_var.set("Ready · check Ollama and the selected model")
        self.input.focus_set()

    def new_chat(self) -> None:
        if self.busy:
            return
        self.messages.clear()
        self.chat.configure(state="normal")
        self.chat.delete("1.0", "end")
        self.chat.configure(state="disabled")
        self._append_notice("New conversation started.")

    def export_chat(self) -> None:
        if not self.messages:
            messagebox.showinfo("Nothing to export", "Send a message first, then you can save the conversation.")
            return
        suggested = f"local-chat-{datetime.now():%Y%m%d-%H%M}.txt"
        path = filedialog.asksaveasfilename(
            title="Save conversation", initialfile=suggested,
            defaultextension=".txt", filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as out:
                for item in self.messages:
                    label = "You" if item["role"] == "user" else "Assistant"
                    out.write(f"{label}:\n{item['content']}\n\n")
            messagebox.showinfo("Chat saved", f"Conversation saved to:\n{path}")
        except OSError as exc:
            messagebox.showerror("Could not save chat", str(exc))


if __name__ == "__main__":
    window = tk.Tk()
    app = OfflineChatApp(window)
    window.mainloop()
