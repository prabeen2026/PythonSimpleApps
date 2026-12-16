import sqlite3
import os
from pathlib import Path
from datetime import date, datetime
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

APP_NAME = "Daily Life Dashboard"
DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "DailyLifeDashboard"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "daily_life.db"


def connect():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, due_date TEXT,
            priority TEXT NOT NULL DEFAULT 'Normal', done INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS habits (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS habit_checks (
            habit_id INTEGER NOT NULL, day TEXT NOT NULL,
            PRIMARY KEY (habit_id, day),
            FOREIGN KEY (habit_id) REFERENCES habits(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        ''')
        db.execute("PRAGMA foreign_keys = ON")


class Dashboard(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("980x680")
        self.minsize(780, 540)
        self.configure(bg="#f3f5f8")
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("vista")
        except tk.TclError:
            self.style.theme_use("clam")
        self.style.configure("TNotebook", background="#f3f5f8", borderwidth=0)
        self.style.configure("TNotebook.Tab", padding=(16, 9), font=("Segoe UI", 10))
        self.style.configure("Treeview", rowheight=29, font=("Segoe UI", 10))
        self.style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        self.style.configure("Title.TLabel", font=("Segoe UI", 22, "bold"), background="#f3f5f8", foreground="#172033")
        self.style.configure("Sub.TLabel", font=("Segoe UI", 10), background="#f3f5f8", foreground="#687386")
        self.style.configure("Card.TLabelframe", padding=14)
        self.style.configure("Card.TLabelframe.Label", font=("Segoe UI", 11, "bold"))

        header = ttk.Frame(self, padding=(24, 20, 24, 8))
        header.pack(fill="x")
        self.heading = ttk.Label(header, text="Your day, in one place", style="Title.TLabel")
        self.heading.pack(anchor="w")
        ttk.Label(header, text=date.today().strftime("%A, %B %d, %Y") + "  ·  Saved only on this computer", style="Sub.TLabel").pack(anchor="w", pady=(4, 0))

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=20, pady=(8, 20))
        self.home = ttk.Frame(self.tabs, padding=18)
        self.tasks_tab = ttk.Frame(self.tabs, padding=18)
        self.habits_tab = ttk.Frame(self.tabs, padding=18)
        self.notes_tab = ttk.Frame(self.tabs, padding=18)
        for frame, label in ((self.home, "Overview"), (self.tasks_tab, "Tasks"), (self.habits_tab, "Habits"), (self.notes_tab, "Notes")):
            self.tabs.add(frame, text=label)
        self.build_home(); self.build_tasks(); self.build_habits(); self.build_notes()
        self.refresh_all()

    def build_home(self):
        self.home.columnconfigure(0, weight=1); self.home.columnconfigure(1, weight=1)
        self.greeting = ttk.Label(self.home, text="", font=("Segoe UI", 16, "bold"))
        self.greeting.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 14))
        self.summary = ttk.Label(self.home, text="", style="Sub.TLabel")
        self.summary.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 18))
        box = ttk.LabelFrame(self.home, text="Today's tasks", style="Card.TLabelframe")
        box.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        self.today_list = tk.Listbox(box, height=12, font=("Segoe UI", 10), activestyle="none", borderwidth=0, highlightthickness=0)
        self.today_list.pack(fill="both", expand=True)
        box2 = ttk.LabelFrame(self.home, text="Quick actions", style="Card.TLabelframe")
        box2.grid(row=2, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(box2, text="Capture it now so you can focus on what matters.", wraplength=310).pack(anchor="w", pady=(4, 16))
        ttk.Button(box2, text="＋  Add a task", command=lambda: self.tabs.select(self.tasks_tab)).pack(fill="x", pady=5)
        ttk.Button(box2, text="✓  Check in on a habit", command=lambda: self.tabs.select(self.habits_tab)).pack(fill="x", pady=5)
        ttk.Button(box2, text="✎  Write a note", command=lambda: self.tabs.select(self.notes_tab)).pack(fill="x", pady=5)
        ttk.Label(box2, text=f"Your information is stored locally at:\n{DATA_DIR}", style="Sub.TLabel", wraplength=340).pack(anchor="w", pady=(22, 0))

    def build_tasks(self):
        self.tasks_tab.columnconfigure(0, weight=1); self.tasks_tab.rowconfigure(1, weight=1)
        ttk.Label(self.tasks_tab, text="Tasks", font=("Segoe UI", 17, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 12))
        row = ttk.Frame(self.tasks_tab); row.grid(row=1, column=0, sticky="nsew")
        row.columnconfigure(0, weight=1); row.rowconfigure(0, weight=1)
        cols = ("status", "title", "due", "priority")
        self.task_tree = ttk.Treeview(row, columns=cols, show="headings", selectmode="browse")
        for col, label, width in (("status", "Done", 70), ("title", "Task", 440), ("due", "Due date", 140), ("priority", "Priority", 110)):
            self.task_tree.heading(col, text=label); self.task_tree.column(col, width=width, anchor="w")
        self.task_tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(row, orient="vertical", command=self.task_tree.yview); sb.grid(row=0, column=1, sticky="ns"); self.task_tree.configure(yscrollcommand=sb.set)
        buttons = ttk.Frame(self.tasks_tab); buttons.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(buttons, text="＋ Add task", command=self.add_task).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Mark done / undo", command=self.toggle_task).pack(side="left", padx=6)
        ttk.Button(buttons, text="Delete", command=self.delete_task).pack(side="left", padx=6)
        ttk.Label(buttons, text="Date format: YYYY-MM-DD (leave blank for no due date)", style="Sub.TLabel").pack(side="right")
        self.task_tree.bind("<Double-1>", lambda _e: self.toggle_task())

    def build_habits(self):
        self.habits_tab.columnconfigure(0, weight=1); self.habits_tab.rowconfigure(1, weight=1)
        ttk.Label(self.habits_tab, text="Habits", font=("Segoe UI", 17, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 6))
        ttk.Label(self.habits_tab, text="Build consistency one check-in at a time. Today's check-ins reset each new day.", style="Sub.TLabel").grid(row=1, column=0, sticky="w", pady=(0, 10))
        self.habit_tree = ttk.Treeview(self.habits_tab, columns=("today", "habit", "streak"), show="headings", selectmode="browse")
        for col, label, width in (("today", "Today", 90), ("habit", "Habit", 480), ("streak", "Current streak", 150)):
            self.habit_tree.heading(col, text=label); self.habit_tree.column(col, width=width, anchor="w")
        self.habit_tree.grid(row=2, column=0, sticky="nsew")
        buttons = ttk.Frame(self.habits_tab); buttons.grid(row=2, column=0, sticky="ew", pady=(12, 0))
        ttk.Button(buttons, text="＋ Add habit", command=self.add_habit).pack(side="left", padx=(0, 6))
        ttk.Button(buttons, text="Check in / undo", command=self.toggle_habit).pack(side="left", padx=6)
        ttk.Button(buttons, text="Delete", command=self.delete_habit).pack(side="left", padx=6)
        self.habit_tree.bind("<Double-1>", lambda _e: self.toggle_habit())

    def build_notes(self):
        self.notes_tab.columnconfigure(0, weight=1); self.notes_tab.rowconfigure(1, weight=1)
        ttk.Label(self.notes_tab, text="Quick notes", font=("Segoe UI", 17, "bold")).grid(row=0, column=0, sticky="w", pady=(0, 12))
        pane = ttk.Panedwindow(self.notes_tab, orient="horizontal"); pane.grid(row=1, column=0, sticky="nsew")
        left = ttk.Frame(pane); right = ttk.Frame(pane); pane.add(left, weight=1); pane.add(right, weight=3)
        left.rowconfigure(0, weight=1); left.columnconfigure(0, weight=1)
        self.note_tree = ttk.Treeview(left, columns=("title", "updated"), show="headings", selectmode="browse")
        self.note_tree.heading("title", text="Title"); self.note_tree.heading("updated", text="Updated")
        self.note_tree.column("title", width=180); self.note_tree.column("updated", width=130)
        self.note_tree.grid(row=0, column=0, sticky="nsew")
        self.note_tree.bind("<<TreeviewSelect>>", self.load_note)
        self.note_title = ttk.Entry(right); self.note_title.pack(fill="x", pady=(0, 8))
        self.note_body = tk.Text(right, wrap="word", font=("Segoe UI", 10), undo=True, padx=10, pady=10)
        self.note_body.pack(fill="both", expand=True)
        controls = ttk.Frame(self.notes_tab); controls.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ttk.Button(controls, text="＋ New note", command=self.new_note).pack(side="left", padx=(0, 6))
        ttk.Button(controls, text="Save note", command=self.save_note).pack(side="left", padx=6)
        ttk.Button(controls, text="Delete note", command=self.delete_note).pack(side="left", padx=6)
        self.current_note_id = None

    def refresh_all(self):
        self.refresh_tasks(); self.refresh_habits(); self.refresh_notes(); self.refresh_home()

    def refresh_tasks(self):
        for item in self.task_tree.get_children(): self.task_tree.delete(item)
        with connect() as db:
            rows = db.execute("SELECT * FROM tasks ORDER BY done, CASE WHEN due_date IS NULL OR due_date='' THEN 1 ELSE 0 END, due_date, CASE priority WHEN 'High' THEN 0 WHEN 'Normal' THEN 1 ELSE 2 END, id DESC").fetchall()
        for r in rows:
            self.task_tree.insert("", "end", iid=str(r["id"]), values=("✓" if r["done"] else "○", r["title"], r["due_date"] or "—", r["priority"]))

    def refresh_home(self):
        with connect() as db:
            today = date.today().isoformat()
            due = db.execute("SELECT COUNT(*) FROM tasks WHERE done=0 AND due_date=?", (today,)).fetchone()[0]
            overdue = db.execute("SELECT COUNT(*) FROM tasks WHERE done=0 AND due_date<>'' AND due_date<?", (today,)).fetchone()[0]
            done = db.execute("SELECT COUNT(*) FROM tasks WHERE done=1").fetchone()[0]
            rows = db.execute("SELECT title, due_date, priority FROM tasks WHERE done=0 AND (due_date=? OR due_date IS NULL OR due_date='') ORDER BY CASE priority WHEN 'High' THEN 0 WHEN 'Normal' THEN 1 ELSE 2 END, due_date", (today,)).fetchall()
        self.greeting.config(text="Good day!" if datetime.now().hour < 17 else "Good evening!")
        self.summary.config(text=f"{due} task(s) due today  ·  {overdue} overdue  ·  {done} completed overall")
        self.today_list.delete(0, "end")
        if not rows: self.today_list.insert("end", "Nothing due today. Enjoy the breathing room!")
        for r in rows: self.today_list.insert("end", f"{r['title']}   ·   {r['priority']}")

    def add_task(self):
        title = simpledialog.askstring("Add task", "What do you need to do?", parent=self)
        if not title or not title.strip(): return
        due = simpledialog.askstring("Due date", "Due date (YYYY-MM-DD), or leave blank:", parent=self)
        if due and due.strip():
            try: datetime.strptime(due.strip(), "%Y-%m-%d")
            except ValueError:
                messagebox.showerror("Invalid date", "Enter the date as YYYY-MM-DD, for example 2026-12-31."); return
        priority = simpledialog.askstring("Priority", "Priority: Low, Normal, or High", initialvalue="Normal", parent=self)
        priority = (priority or "Normal").strip().capitalize()
        if priority not in ("Low", "Normal", "High"): priority = "Normal"
        with connect() as db: db.execute("INSERT INTO tasks(title,due_date,priority,created_at) VALUES(?,?,?,?)", (title.strip(), (due or "").strip(), priority, datetime.now().isoformat(timespec="seconds")))
        self.refresh_all()

    def selected(self, tree):
        sel = tree.selection()
        return sel[0] if sel else None

    def toggle_task(self):
        item = self.selected(self.task_tree)
        if not item: messagebox.showinfo("Select a task", "Choose a task first."); return
        with connect() as db: db.execute("UPDATE tasks SET done=1-done WHERE id=?", (item,))
        self.refresh_all()

    def delete_task(self):
        item = self.selected(self.task_tree)
        if not item: messagebox.showinfo("Select a task", "Choose a task first."); return
        if messagebox.askyesno("Delete task", "Delete this task?", parent=self):
            with connect() as db: db.execute("DELETE FROM tasks WHERE id=?", (item,))
            self.refresh_all()

    def refresh_habits(self):
        for item in self.habit_tree.get_children(): self.habit_tree.delete(item)
        today = date.today()
        with connect() as db:
            habits = db.execute("SELECT * FROM habits ORDER BY name COLLATE NOCASE").fetchall()
            checks = {r[0] for r in db.execute("SELECT habit_id FROM habit_checks WHERE day=?", (today.isoformat(),)).fetchall()}
            all_checks = {r[0]: set() for r in habits}
            for r in db.execute("SELECT habit_id,day FROM habit_checks ORDER BY day DESC").fetchall(): all_checks[r[0]].add(r[1])
        for h in habits:
            streak = 0; day = today
            days = all_checks[h["id"]]
            while day.isoformat() in days:
                streak += 1; day = date.fromordinal(day.toordinal() - 1)
            self.habit_tree.insert("", "end", iid=str(h["id"]), values=("✓" if h["id"] in checks else "○", h["name"], f"{streak} day(s)"))

    def add_habit(self):
        name = simpledialog.askstring("Add habit", "Habit to track (for example, Read 10 minutes):", parent=self)
        if not name or not name.strip(): return
        try:
            with connect() as db: db.execute("INSERT INTO habits(name,created_at) VALUES(?,?)", (name.strip(), datetime.now().isoformat(timespec="seconds")))
        except sqlite3.IntegrityError: messagebox.showinfo("Already exists", "That habit is already on your list.", parent=self)
        self.refresh_all()

    def toggle_habit(self):
        item = self.selected(self.habit_tree)
        if not item: messagebox.showinfo("Select a habit", "Choose a habit first."); return
        today = date.today().isoformat()
        with connect() as db:
            exists = db.execute("SELECT 1 FROM habit_checks WHERE habit_id=? AND day=?", (item, today)).fetchone()
            if exists: db.execute("DELETE FROM habit_checks WHERE habit_id=? AND day=?", (item, today))
            else: db.execute("INSERT INTO habit_checks(habit_id,day) VALUES(?,?)", (item, today))
        self.refresh_all()

    def delete_habit(self):
        item = self.selected(self.habit_tree)
        if not item: messagebox.showinfo("Select a habit", "Choose a habit first."); return
        if messagebox.askyesno("Delete habit", "Delete this habit and its check-in history?", parent=self):
            with connect() as db:
                db.execute("DELETE FROM habit_checks WHERE habit_id=?", (item,)); db.execute("DELETE FROM habits WHERE id=?", (item,))
            self.refresh_all()

    def refresh_notes(self):
        selected = self.current_note_id
        for item in self.note_tree.get_children(): self.note_tree.delete(item)
        with connect() as db: rows = db.execute("SELECT id,title,updated_at FROM notes ORDER BY updated_at DESC").fetchall()
        for r in rows:
            updated = r["updated_at"].replace("T", " ")[:16]
            self.note_tree.insert("", "end", iid=str(r["id"]), values=(r["title"], updated))
        if selected and self.note_tree.exists(str(selected)): self.note_tree.selection_set(str(selected))

    def load_note(self, _event=None):
        item = self.selected(self.note_tree)
        if not item: return
        with connect() as db: row = db.execute("SELECT * FROM notes WHERE id=?", (item,)).fetchone()
        if row:
            self.current_note_id = row["id"]
            self.note_title.delete(0, "end"); self.note_title.insert(0, row["title"])
            self.note_body.delete("1.0", "end"); self.note_body.insert("1.0", row["body"])

    def new_note(self):
        self.current_note_id = None
        self.note_tree.selection_remove(self.note_tree.selection())
        self.note_title.delete(0, "end"); self.note_body.delete("1.0", "end"); self.note_title.focus_set()

    def save_note(self):
        title = self.note_title.get().strip()
        body = self.note_body.get("1.0", "end-1c").strip()
        if not title: messagebox.showinfo("Add a title", "Give your note a short title.", parent=self); self.note_title.focus_set(); return
        now = datetime.now().isoformat(timespec="seconds")
        with connect() as db:
            if self.current_note_id:
                db.execute("UPDATE notes SET title=?,body=?,updated_at=? WHERE id=?", (title, body, now, self.current_note_id))
            else:
                cur = db.execute("INSERT INTO notes(title,body,updated_at) VALUES(?,?,?)", (title, body, now)); self.current_note_id = cur.lastrowid
        self.refresh_all(); self.note_tree.selection_set(str(self.current_note_id))
        messagebox.showinfo("Saved", "Your note has been saved on this computer.", parent=self)

    def delete_note(self):
        if not self.current_note_id: messagebox.showinfo("Select a note", "Choose a saved note first."); return
        if messagebox.askyesno("Delete note", "Delete this note?", parent=self):
            with connect() as db: db.execute("DELETE FROM notes WHERE id=?", (self.current_note_id,))
            self.current_note_id = None; self.new_note(); self.refresh_all()


if __name__ == "__main__":
    init_db()
    Dashboard().mainloop()

