"""QuillForge: a lightweight tabbed text editor built with Python's Tkinter."""
from __future__ import annotations

import keyword
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk


class EditorTab:
    def __init__(self, app: "QuillForge", path: Path | None = None, content: str = ""):
        self.app, self.path = app, path
        self.frame = ttk.Frame(app.tabs)
        self.lines = tk.Text(self.frame, width=4, padx=5, takefocus=0, border=0,
                             background="#20242b", foreground="#8993a3", state="disabled")
        self.text = tk.Text(self.frame, undo=True, wrap="none", font=("Consolas", 11),
                            background="#171a21", foreground="#e6e9ef", insertbackground="white",
                            selectbackground="#394b68", padx=8, pady=8, tabs=(32,))
        ybar = ttk.Scrollbar(self.frame, orient="vertical", command=self._yscroll)
        xbar = ttk.Scrollbar(self.frame, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=self._yscrollbar, xscrollcommand=xbar.set)
        self.lines.grid(row=0, column=0, sticky="ns"); self.text.grid(row=0, column=1, sticky="nsew")
        ybar.grid(row=0, column=2, sticky="ns"); xbar.grid(row=1, column=1, sticky="ew")
        self.frame.rowconfigure(0, weight=1); self.frame.columnconfigure(1, weight=1)
        self.text.insert("1.0", content)
        self.text.bind("<KeyRelease>", self.changed); self.text.bind("<<Paste>>", self.changed)
        self.text.bind("<MouseWheel>", self.changed)
        for tag, color in (("keyword", "#c792ea"), ("string", "#c3e88d"), ("comment", "#697b92")):
            self.text.tag_configure(tag, foreground=color)
        self.refresh()

    def _yscroll(self, *args):
        self.text.yview(*args); self.lines.yview(*args)

    def _yscrollbar(self, first, last):
        self.lines.yview_moveto(first); self.app._active_scroll.set(first, last)

    def changed(self, _event=None):
        self.refresh()

    def refresh(self):
        count = int(self.text.index("end-1c").split(".")[0])
        self.lines.configure(state="normal"); self.lines.delete("1.0", "end")
        self.lines.insert("1.0", "\n".join(map(str, range(1, count + 1)))); self.lines.configure(state="disabled")
        self.app.update_title(self)
        self.highlight()

    def highlight(self):
        for tag in ("keyword", "string", "comment"):
            self.text.tag_remove(tag, "1.0", "end")
        source = self.text.get("1.0", "end-1c")
        for match in re.finditer(r"#.*|(['\"])(?:\\.|(?!\1).)*?\1|\b[A-Za-z_]\w*\b", source):
            value = match.group()
            tag = "comment" if value.startswith("#") else "string" if value[:1] in "'\"" else "keyword" if keyword.iskeyword(value) else None
            if tag:
                a = f"1.0+{match.start()}c"; b = f"1.0+{match.end()}c"; self.text.tag_add(tag, a, b)


class QuillForge(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("QuillForge"); self.geometry("1000x680"); self.minsize(650, 420)
        self.configure(background="#171a21"); self.tabs = ttk.Notebook(self); self.tabs.pack(fill="both", expand=True)
        self._active_scroll = tk.StringVar()
        self.tabs.bind("<<NotebookTabChanged>>", lambda _e: self.update_title(self.current()))
        self.make_menu(); self.bind_shortcuts(); self.new_file()
        self.status = ttk.Label(self, text="Ready", anchor="w", padding=5); self.status.pack(fill="x")

    def current(self):
        selected = self.tabs.select()
        return next((tab for tab in getattr(self, "editors", []) if str(tab.frame) == selected), None)

    def make_menu(self):
        menu = tk.Menu(self); self.config(menu=menu)
        filemenu = tk.Menu(menu, tearoff=False); menu.add_cascade(label="File", menu=filemenu)
        for label, command, accel in [("New", self.new_file, "Ctrl+N"), ("Open…", self.open_file, "Ctrl+O"), ("Save", self.save, "Ctrl+S"), ("Save As…", self.save_as, "Ctrl+Shift+S")]:
            filemenu.add_command(label=label, command=command, accelerator=accel)
        filemenu.add_separator(); filemenu.add_command(label="Close Tab", command=self.close_tab, accelerator="Ctrl+W")
        edit = tk.Menu(menu, tearoff=False); menu.add_cascade(label="Edit", menu=edit)
        edit.add_command(label="Find…", command=self.find, accelerator="Ctrl+F"); edit.add_command(label="Replace…", command=self.replace, accelerator="Ctrl+H")

    def bind_shortcuts(self):
        for seq, fn in [("<Control-n>", self.new_file), ("<Control-o>", self.open_file), ("<Control-s>", self.save), ("<Control-Shift-S>", self.save_as), ("<Control-w>", self.close_tab), ("<Control-f>", self.find), ("<Control-h>", self.replace)]: self.bind(seq, lambda e, f=fn: (f(), "break")[1])

    def new_file(self, content="", path=None):
        if not hasattr(self, "editors"): self.editors = []
        tab = EditorTab(self, path, content); self.editors.append(tab); self.tabs.add(tab.frame, text="")
        self.tabs.select(tab.frame); self.update_title(tab)

    def update_title(self, tab):
        if not tab or not hasattr(self, "tabs"): return
        name = tab.path.name if tab.path else "Untitled"
        label = name + ("" if tab.path else " *")
        try: self.tabs.tab(tab.frame, text=label)
        except tk.TclError: return
        self.title(f"{name} — QuillForge")

    def open_file(self):
        name = filedialog.askopenfilename()
        if name:
            try: self.new_file(Path(name).read_text(encoding="utf-8"), Path(name))
            except (OSError, UnicodeError) as exc: messagebox.showerror("Open failed", str(exc))

    def save(self):
        tab = self.current()
        if not tab: return
        if not tab.path: return self.save_as()
        try: tab.path.write_text(tab.text.get("1.0", "end-1c"), encoding="utf-8"); self.status.configure(text=f"Saved {tab.path}")
        except OSError as exc: messagebox.showerror("Save failed", str(exc))
        self.update_title(tab)

    def save_as(self):
        tab = self.current()
        if tab:
            name = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt"), ("Python files", "*.py"), ("All files", "*.*")])
            if name: tab.path = Path(name); self.save()

    def close_tab(self):
        tab = self.current()
        if tab:
            if tab.path is None and tab.text.get("1.0", "end-1c") and not messagebox.askyesno("Close tab", "Close this untitled tab without saving?"): return
            self.tabs.forget(tab.frame); self.editors.remove(tab)
            if not self.editors: self.new_file()

    def find(self):
        tab = self.current(); term = simpledialog.askstring("Find", "Find text:")
        if tab and term:
            tab.text.tag_remove("found", "1.0", "end"); tab.text.tag_configure("found", background="#68572e")
            start = "1.0"; total = 0
            while True:
                pos = tab.text.search(term, start, stopindex="end", nocase=True)
                if not pos: break
                end = f"{pos}+{len(term)}c"; tab.text.tag_add("found", pos, end); start = end; total += 1
            self.status.configure(text=f"Found {total} match(es)")

    def replace(self):
        tab = self.current()
        if tab:
            find = simpledialog.askstring("Replace", "Find:")
            if find:
                replacement = simpledialog.askstring("Replace", "Replace with:")
                if replacement is not None:
                    content = tab.text.get("1.0", "end-1c"); tab.text.delete("1.0", "end"); tab.text.insert("1.0", content.replace(find, replacement)); tab.changed()


if __name__ == "__main__":
    QuillForge().mainloop()
