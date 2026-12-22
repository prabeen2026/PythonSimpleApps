"""OfficeDesk — a small Windows desktop office suite."""
import tkinter as tk
import ast
import operator
import re
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
from docx import Document
from docx.shared import Pt
from pptx import Presentation
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.utils.cell import range_boundaries

APP = "OfficeDesk"


class Editor(ttk.Frame):
    extension = ""
    label = ""

    def __init__(self, parent, app):
        super().__init__(parent, padding=12)
        self.app = app
        self.path = None
        self.dirty = False
        self.imported = False

    def changed(self, *args):
        self.dirty = True
        self.app.update_title()

    def confirm(self):
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(APP, f"Save changes to {self.label}?")
        if answer is None:
            return False
        return self.save() if answer else True

    def save(self, as_new=False):
        path = self.path
        if as_new or not path:
            path = filedialog.asksaveasfilename(
                defaultextension=self.extension,
                filetypes=[(self.label, "*" + self.extension)],
                initialfile=Path(self.path).name if self.path else "")
        if not path:
            return False
        if self.imported and self.extension in (".docx", ".pptx") and self.path:
            if Path(path).resolve() == Path(self.path).resolve():
                if not messagebox.askyesno(APP, "Saving may remove pictures, tables or custom layouts. Overwrite the original file?"):
                    return False
        try:
            self.write_file(path)
        except Exception as exc:
            messagebox.showerror(APP, f"Could not save file.\n{exc}")
            return False
        self.path, self.dirty = path, False
        self.imported = False
        self.app.update_title()
        return True

    def open(self):
        path = filedialog.askopenfilename(filetypes=[(self.label, "*" + self.extension)])
        if not path or not self.confirm():
            return
        try:
            self.read_file(path)
        except Exception as exc:
            messagebox.showerror(APP, f"Could not open file.\n{exc}")
            return
        self.path, self.dirty = path, False
        self.imported = True
        self.app.update_title()

    def new(self):
        if self.confirm():
            self.clear()
            self.path, self.dirty = None, False
            self.imported = False
            self.app.update_title()


class WordEditor(Editor):
    extension, label = ".docx", "Word document"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        self.styles = set()
        self.fonts = {}
        for title, tag in [("Bold", "bold"), ("Italic", "italic"), ("Underline", "underline")]:
            ttk.Button(bar, text=title, command=lambda t=tag: self.toggle(t)).pack(side="left", padx=2)
        ttk.Button(bar, text="Heading", command=self.heading).pack(side="left", padx=8)
        self.size = tk.StringVar(value="12")
        ttk.Label(bar, text="Size").pack(side="left")
        sizebox = ttk.Combobox(bar, textvariable=self.size, values=[10, 12, 14, 16, 18, 24, 32], width=4)
        sizebox.pack(side="left", padx=4)
        sizebox.bind("<<ComboboxSelected>>", self.resize)
        sizebox.bind("<Return>", self.resize)
        frame = ttk.Frame(self)
        frame.pack(fill="both", expand=True)
        self.body = tk.Text(frame, wrap="word", undo=True, font=("Calibri", 12), padx=28, pady=22)
        scroll = ttk.Scrollbar(frame, command=self.body.yview)
        self.body.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.body.pack(fill="both", expand=True)
        self.body.tag_configure("bold", font=("Calibri", 12, "bold"))
        self.body.tag_configure("italic", font=("Calibri", 12, "italic"))
        self.body.tag_configure("underline", underline=True)
        self.body.tag_configure("heading", font=("Calibri", 22, "bold"))
        self.body.bind("<<Modified>>", self.modified)

    def modified(self, event=None):
        if self.body.edit_modified():
            self.changed()
            self.body.edit_modified(False)

    def selection(self):
        try:
            return self.body.index("sel.first"), self.body.index("sel.last")
        except tk.TclError:
            messagebox.showinfo(APP, "Select text to format first.")
            return None

    def toggle(self, tag):
        span = self.selection()
        if span:
            if tag in self.body.tag_names(span[0]):
                self.body.tag_remove(tag, *span)
            else:
                self.body.tag_add(tag, *span)
            self.changed()

    def heading(self):
        span = self.selection()
        if span:
            self.body.tag_add("heading", *span)
            self.changed()

    def resize(self, event=None):
        span = self.selection()
        if span:
            try:
                n = int(self.size.get())
                if not 6 <= n <= 72:
                    raise ValueError()
            except ValueError:
                messagebox.showerror(APP, "Choose a size from 6 to 72.")
                return
            tag = f"size{n}"
            self.body.tag_configure(tag, font=("Calibri", n))
            for old in self.body.tag_names():
                if old.startswith("size"):
                    self.body.tag_remove(old, *span)
            self.body.tag_add(tag, *span)
            self.changed()

    def clear(self):
        self.body.delete("1.0", "end")
        self.body.edit_reset()
        self.body.edit_modified(False)

    def write_file(self, path):
        doc = Document()
        paragraph = doc.add_paragraph()
        for kind, value, index in self.body.dump("1.0", "end-1c", text=True, tag=True):
            if kind != "text":
                continue
            tags = self.body.tag_names(index)
            pieces = value.split("\n")
            for i, piece in enumerate(pieces):
                if i:
                    paragraph = doc.add_paragraph()
                if piece:
                    run = paragraph.add_run(piece)
                    run.bold = "bold" in tags or "heading" in tags
                    run.italic = "italic" in tags
                    run.underline = "underline" in tags
                    sizes = [int(t[4:]) for t in tags if t.startswith("size") and t[4:].isdigit()]
                    if sizes or "heading" in tags:
                        run.font.size = Pt(sizes[-1] if sizes else 22)
        doc.save(path)

    def read_file(self, path):
        doc = Document(path)
        self.clear()
        for i, para in enumerate(doc.paragraphs):
            if i:
                self.body.insert("end", "\n")
            for run in para.runs:
                tags = []
                if run.bold:
                    tags.append("bold")
                if run.italic:
                    tags.append("italic")
                if run.underline:
                    tags.append("underline")
                if para.style.name.startswith("Heading"):
                    tags.append("heading")
                if run.font.size:
                    tag = f"size{round(run.font.size.pt)}"
                    self.body.tag_configure(tag, font=("Calibri", round(run.font.size.pt)))
                    tags.append(tag)
                self.body.insert("end", run.text, tuple(tags))
        self.body.edit_modified(False)


class SlideEditor(Editor):
    extension, label = ".pptx", "PowerPoint presentation"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.slides = [["Presentation title", "Add your text here"]]
        self.index = 0
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 10))
        for label, command in [("Previous", lambda: self.move(-1)), ("Next", lambda: self.move(1)),
                               ("Add slide", self.add), ("Delete slide", self.delete)]:
            ttk.Button(bar, text=label, command=command).pack(side="left", padx=3)
        self.counter = ttk.Label(bar)
        self.counter.pack(side="right")
        ttk.Label(self, text="Slide title").pack(anchor="w")
        self.titlevar = tk.StringVar()
        ttk.Entry(self, textvariable=self.titlevar, font=("Calibri", 20)).pack(fill="x", pady=(3, 14))
        ttk.Label(self, text="Slide text").pack(anchor="w")
        self.body = tk.Text(self, font=("Calibri", 16), wrap="word", padx=16, pady=16, undo=True)
        self.body.pack(fill="both", expand=True, pady=4)
        self.show_slide()


        self.titlevar.trace_add("write", self.on_title)
        self.body.bind("<<Modified>>", self.on_body)

    def on_title(self, *args):
        if getattr(self, "loading", False):
            return
        self.slides[self.index][0] = self.titlevar.get()
        self.changed()

    def on_body(self, event=None):
        if self.body.edit_modified():
            self.slides[self.index][1] = self.body.get("1.0", "end-1c")
            self.body.edit_modified(False)
            self.changed()

    def sync(self):
        self.slides[self.index] = [self.titlevar.get(), self.body.get("1.0", "end-1c")]

    def show_slide(self):
        self.loading = True
        self.titlevar.set(self.slides[self.index][0])
        self.body.delete("1.0", "end")
        self.body.insert("1.0", self.slides[self.index][1])
        self.body.edit_modified(False)
        self.counter.configure(text=f"Slide {self.index + 1} of {len(self.slides)}")
        self.loading = False

    def move(self, delta):
        self.sync()
        self.index = max(0, min(len(self.slides) - 1, self.index + delta))
        self.show_slide()

    def add(self):
        self.sync()
        self.slides.insert(self.index + 1, ["New slide", ""])
        self.index += 1
        self.show_slide()
        self.changed()

    def delete(self):
        if len(self.slides) == 1:
            messagebox.showinfo(APP, "Keep at least one slide.")
            return
        if messagebox.askyesno(APP, "Delete this slide?"):
            self.slides.pop(self.index)
            self.index = min(self.index, len(self.slides) - 1)
            self.show_slide()
            self.changed()

    def clear(self):
        self.slides, self.index = [["Presentation title", ""]], 0
        self.show_slide()

    def write_file(self, path):
        self.sync()
        prs = Presentation()
        for title, body in self.slides:
            slide = prs.slides.add_slide(prs.slide_layouts[1])
            slide.shapes.title.text = title
            slide.placeholders[1].text = body
        prs.save(path)

    def read_file(self, path):
        prs = Presentation(path)
        slides = []
        for slide in prs.slides:
            title_shape = slide.shapes.title
            title = title_shape.text if title_shape else ""
            body = "\n".join(shape.text for shape in slide.shapes
                             if shape.has_text_frame and
                             (title_shape is None or shape.shape_id != title_shape.shape_id) and shape.text)
            slides.append([title, body])
        self.slides, self.index = slides or [["", ""]], 0
        self.show_slide()


def calculate_cell(ws, address, visiting=None):
    """Evaluate a small, explicitly supported subset of spreadsheet formulas."""
    visiting = set() if visiting is None else visiting
    address = address.replace("$", "").upper()
    if address in visiting or len(visiting) >= 100:
        raise ValueError("Circular reference")
    value = ws[address].value
    if not isinstance(value, str) or not value.startswith("="):
        return value
    visiting = visiting | {address}
    pattern = r"(?<![A-Za-z0-9_])\$?[A-Za-z]{1,3}\$?\d+(?::\$?[A-Za-z]{1,3}\$?\d+)?(?![A-Za-z0-9_])"
    def replace(match):
        ref = match.group().replace("$", "").upper()
        return f'RANGE("{ref}")' if ":" in ref else f'CELL("{ref}")'
    expression = re.sub(pattern, replace, value[1:]).replace("^", "**")
    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 250:
        raise ValueError("Formula too long")
    binary = {ast.Add: operator.add, ast.Sub: operator.sub,
              ast.Mult: operator.mul, ast.Div: operator.truediv}
    def number(v):
        if v is None:
            return 0
        if isinstance(v, (int, float)):
            return v
        raise ValueError("Non-numeric value")
    def evaluate(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float, str)):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            n = number(evaluate(node.operand))
            return n if isinstance(node.op, ast.UAdd) else -n
        if isinstance(node, ast.BinOp) and type(node.op) in binary:
            return binary[type(node.op)](number(evaluate(node.left)), number(evaluate(node.right)))
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Pow):
            base, exponent = number(evaluate(node.left)), number(evaluate(node.right))
            if abs(base) > 1e10 or abs(exponent) > 10:
                raise ValueError("Power out of range")
            result = float(base) ** float(exponent)
            if isinstance(result, complex):
                raise ValueError("Complex result")
            return result
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            name = node.func.id.upper()
            args = [evaluate(arg) for arg in node.args]
            if name == "CELL" and len(args) == 1:
                return calculate_cell(ws, args[0], visiting)
            if name == "RANGE" and len(args) == 1:
                left, top, right, bottom = range_boundaries(args[0])
                if (right-left+1) * (bottom-top+1) > 10000:
                    raise ValueError("Range too large")
                return [calculate_cell(ws, f"{get_column_letter(c)}{r}", visiting)
                        for r in range(top, bottom+1) for c in range(left, right+1)]
            flat = [v for arg in args for v in (arg if isinstance(arg, list) else [arg])
                    if isinstance(v, (int, float))]
            if name == "SUM":
                return sum(flat)
            if name == "COUNT":
                return len(flat)
            if name == "AVERAGE":
                return sum(flat) / len(flat)
            if name == "MIN":
                return min(flat)
            if name == "MAX":
                return max(flat)
        raise ValueError("Unsupported formula")
    return evaluate(tree.body)


class SheetEditor(Editor):
    extension, label = ".xlsx", "Excel workbook"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.book = Workbook()
        self.row, self.col = 1, 1
        self.limit_rows, self.limit_cols = 100, 26
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        self.address = ttk.Label(bar, width=8)
        self.address.pack(side="left")
        self.value = tk.StringVar()
        self.entry = entry = ttk.Entry(bar, textvariable=self.value)
        entry.pack(side="left", fill="x", expand=True, padx=4)
        entry.bind("<Return>", self.commit)
        entry.bind("<KeyRelease>", lambda e: self.changed() if e.keysym != "Return" else None)
        ttk.Button(bar, text="Apply", command=self.commit).pack(side="left")
        ttk.Button(bar, text="Bold cell", command=self.bold).pack(side="left", padx=4)
        area = ttk.Frame(self)
        area.pack(fill="both", expand=True)
        columns = [str(i) for i in range(1, self.limit_cols + 1)]
        self.gridview = ttk.Treeview(area, columns=columns, show="tree headings", selectmode="browse")
        self.gridview.heading("#0", text="#")
        self.gridview.column("#0", width=48, stretch=False)
        for i, col in enumerate(columns, 1):
            self.gridview.heading(col, text=get_column_letter(i))
            self.gridview.column(col, width=100, minwidth=70, stretch=False)
        sy = ttk.Scrollbar(area, orient="vertical", command=self.gridview.yview)
        sx = ttk.Scrollbar(area, orient="horizontal", command=self.gridview.xview)
        self.gridview.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        area.rowconfigure(0, weight=1)
        area.columnconfigure(0, weight=1)
        self.gridview.grid(row=0, column=0, sticky="nsew")
        sy.grid(row=0, column=1, sticky="ns")
        sx.grid(row=1, column=0, sticky="ew")
        self.gridview.bind("<ButtonRelease-1>", self.select)
        self.gridview.bind("<Double-1>", self.edit)
        self.sheets = ttk.Combobox(self, state="readonly", width=22)
        foot = ttk.Frame(self)
        foot.pack(fill="x", pady=6)
        self.sheets.pack(in_=foot, side="left")
        self.sheets.bind("<<ComboboxSelected>>", self.switch)
        ttk.Button(foot, text="Add sheet", command=self.add_sheet).pack(side="left", padx=6)
        self.refresh()

    def refresh(self):
        self.sheets.configure(values=self.book.sheetnames)
        self.sheets.set(self.book.active.title)
        self.gridview.delete(*self.gridview.get_children())
        ws = self.book.active
        for r in range(1, self.limit_rows + 1):
            vals = [self.display(r, c) for c in range(1, self.limit_cols + 1)]
            self.gridview.insert("", "end", iid=str(r), text=str(r),
                                 values=["" if v is None else str(v) for v in vals])
        self.row, self.col = 1, 1
        self.show_value()

    def display(self, row, col):
        ws = self.book.active
        value = ws.cell(row, col).value
        if isinstance(value, str) and value.startswith("="):
            try:
                value = calculate_cell(ws, f"{get_column_letter(col)}{row}")
            except (ValueError, TypeError, SyntaxError, ArithmeticError, KeyError, RecursionError):
                return "#ERROR!"
        return value

    def show_value(self):
        self.address.configure(text=f"{get_column_letter(self.col)}{self.row}")
        val = self.book.active.cell(self.row, self.col).value
        self.value.set("" if val is None else str(val))

    def select(self, event):
        row = self.gridview.identify_row(event.y)
        col = self.gridview.identify_column(event.x)
        if row and col and col != "#0":
            self.commit_pending()
            self.row, self.col = int(row), int(col[1:])
            self.show_value()

    def commit_pending(self):
        old = self.book.active.cell(self.row, self.col).value
        if self.value.get() != ("" if old is None else str(old)):
            self.commit()

    def edit(self, event):
        self.select(event)
        self.entry.focus_set()
        self.entry.selection_range(0, "end")

    def commit(self, event=None):
        value = self.value.get()
        if value == "":
            value = None
        elif not value.startswith("="):
            try:
                value = int(value)
            except ValueError:
                try:
                    value = float(value)
                except ValueError:
                    pass
        self.book.active.cell(self.row, self.col).value = value
        for r in range(1, self.limit_rows + 1):
            vals = [self.display(r, c) for c in range(1, self.limit_cols + 1)]
            self.gridview.item(str(r), values=["" if v is None else str(v) for v in vals])
        self.changed()

    def bold(self):
        from copy import copy
        cell = self.book.active.cell(self.row, self.col)
        f = copy(cell.font)
        f.bold = not f.bold
        cell.font = f
        self.changed()

    def switch(self, event=None):
        self.commit_pending()
        self.book.active = self.book.sheetnames.index(self.sheets.get())
        self.refresh()

    def add_sheet(self):
        name = simpledialog.askstring(APP, "Sheet name")
        if not name:
            return
        try:
            self.commit_pending()
            ws = self.book.create_sheet(name)
            self.book.active = self.book.sheetnames.index(ws.title)
            self.refresh()
            self.changed()
        except ValueError as exc:
            messagebox.showerror(APP, str(exc))

    def clear(self):
        self.book = Workbook()
        self.refresh()

    def write_file(self, path):
        self.commit_pending()
        self.book.save(path)

    def read_file(self, path):
        self.book = load_workbook(path)
        self.refresh()


class OfficeDesk(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP)
        self.geometry("1100x720")
        self.minsize(760, 480)
        style = ttk.Style(self)
        if "vista" in style.theme_names():
            style.theme_use("vista")
        header = ttk.Frame(self, padding=(14, 10))
        header.pack(fill="x")
        ttk.Label(header, text=APP, font=("Segoe UI", 20, "bold")).pack(side="left")
        ttk.Label(header, text="Document workspace", font=("Segoe UI", 11)).pack(side="left", padx=15)
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self.editors = []
        for cls, name in [(WordEditor, "Word"), (SlideEditor, "PowerPoint"), (SheetEditor, "Excel")]:
            editor = cls(self.tabs, self)
            self.editors.append(editor)
            self.tabs.add(editor, text=name)
        self.status = ttk.Label(self, padding=(14, 5))
        self.status.pack(fill="x")
        menu = tk.Menu(self)
        filemenu = tk.Menu(menu, tearoff=False)
        for label, command, key in [
            ("New", lambda: self.current().new(), "Ctrl+N"),
            ("Open", lambda: self.current().open(), "Ctrl+O"),
            ("Save", lambda: self.current().save(), "Ctrl+S"),
            ("Save as", lambda: self.current().save(True), "Ctrl+Shift+S"),
        ]:
            filemenu.add_command(label=label, command=command, accelerator=key)
        filemenu.add_separator()
        filemenu.add_command(label="Exit", command=self.close)
        menu.add_cascade(label="File", menu=filemenu)
        self.configure(menu=menu)
        for key, action in [
            ("<Control-n>", lambda: self.current().new()),
            ("<Control-o>", lambda: self.current().open()),
            ("<Control-s>", lambda: self.current().save()),
            ("<Control-Shift-S>", lambda: self.current().save(True)),
        ]:
            self.bind(key, lambda event, fn=action: (fn(), "break")[1])
        self.tabs.bind("<<NotebookTabChanged>>", lambda e: self.update_title())
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.update_title()

    def current(self):
        return self.editors[self.tabs.index(self.tabs.select())]

    def update_title(self):
        if not getattr(self, "editors", None) or not hasattr(self, "status"):
            return
        editor = self.current()
        name = Path(editor.path).name if editor.path else "Untitled" + editor.extension
        self.title(f"{name}{' *' if editor.dirty else ''} — {APP}")
        self.status.configure(text=f"{editor.label}  |  {editor.path or 'Not saved yet'}")
        for i, item in enumerate(self.editors):
            self.tabs.tab(item, text=["Word", "PowerPoint", "Excel"][i] + (" *" if item.dirty else ""))

    def close(self):
        for editor in self.editors:
            if editor.dirty:
                self.tabs.select(editor)
                if not editor.confirm():
                    return
        self.destroy()


if __name__ == "__main__":
    OfficeDesk().mainloop()

