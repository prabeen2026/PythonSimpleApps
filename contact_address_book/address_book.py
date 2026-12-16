import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path

DB_PATH = Path(__file__).with_name("contacts.db")

class AddressBook(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Contact Address Book")
        self.geometry("980x590")
        self.minsize(780, 480)
        self.selected_id = None
        self.init_db()
        self.build_ui()
        self.refresh()

    def connect(self):
        return sqlite3.connect(DB_PATH)

    def init_db(self):
        with self.connect() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                first_name TEXT NOT NULL, last_name TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
                address TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT '')""")

    def build_ui(self):
        self.columnconfigure(0, weight=1); self.rowconfigure(1, weight=1)
        ttk.Label(self, text="Contact Address Book", font=("Segoe UI", 20, "bold")).grid(row=0, column=0, sticky="w", padx=16, pady=12)
        body = ttk.Frame(self, padding=(16, 0, 16, 12)); body.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=2); body.columnconfigure(1, weight=3); body.rowconfigure(1, weight=1)
        bar = ttk.Frame(body); bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(bar, text="Search").pack(side="left")
        self.search = tk.StringVar(); entry = ttk.Entry(bar, textvariable=self.search, width=32); entry.pack(side="left", padx=8)
        self.search.trace_add("write", lambda *_: self.refresh())
        ttk.Button(bar, text="Clear search", command=lambda: self.search.set("")).pack(side="left")
        self.tree = ttk.Treeview(body, columns=("name", "phone", "email"), show="headings", selectmode="browse")
        for col, label, width in (("name","Name",150),("phone","Phone",115),("email","Email",180)):
            self.tree.heading(col, text=label); self.tree.column(col, width=width, anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew", padx=(0, 14)); self.tree.bind("<<TreeviewSelect>>", self.select_contact)
        form = ttk.Frame(body); form.grid(row=1, column=1, sticky="nsew"); form.columnconfigure(1, weight=1)
        self.vars = {k: tk.StringVar() for k in ("first_name","last_name","phone","email")}
        labels = [("First name *","first_name"),("Last name","last_name"),("Phone","phone"),("Email","email")]
        for i,(label,key) in enumerate(labels):
            ttk.Label(form,text=label).grid(row=i,column=0,sticky="w",pady=5); ttk.Entry(form,textvariable=self.vars[key]).grid(row=i,column=1,sticky="ew",pady=5)
        ttk.Label(form,text="Address").grid(row=4,column=0,sticky="nw",pady=5)
        self.address = tk.Text(form,height=4,wrap="word"); self.address.grid(row=4,column=1,sticky="ew",pady=5)
        ttk.Label(form,text="Notes").grid(row=5,column=0,sticky="nw",pady=5)
        self.notes = tk.Text(form,height=5,wrap="word"); self.notes.grid(row=5,column=1,sticky="ew",pady=5)
        buttons=ttk.Frame(form); buttons.grid(row=6,column=0,columnspan=2,sticky="w",pady=12)
        ttk.Button(buttons,text="Add new",command=self.clear_form).pack(side="left",padx=(0,6))
        ttk.Button(buttons,text="Save contact",command=self.save).pack(side="left",padx=6)
        ttk.Button(buttons,text="Delete",command=self.delete).pack(side="left",padx=6)
        ttk.Label(self,text="Contacts are stored locally in contacts.db beside this program.",foreground="#555").grid(row=2,column=0,sticky="w",padx=16,pady=(0,10))

    def refresh(self):
        if not hasattr(self,"tree"): return
        for item in self.tree.get_children(): self.tree.delete(item)
        q=f"%{self.search.get().strip()}%"
        with self.connect() as db:
            rows=db.execute("SELECT id,first_name,last_name,phone,email FROM contacts WHERE first_name LIKE ? OR last_name LIKE ? OR phone LIKE ? OR email LIKE ? OR address LIKE ? ORDER BY last_name,first_name",(q,q,q,q,q)).fetchall()
        for row in rows: self.tree.insert("","end",iid=str(row[0]),values=(f"{row[1]} {row[2]}".strip(),row[3],row[4]))

    def select_contact(self,_=None):
        sel=self.tree.selection()
        if not sel:return
        self.selected_id=int(sel[0])
        with self.connect() as db: row=db.execute("SELECT first_name,last_name,phone,email,address,notes FROM contacts WHERE id=?",(self.selected_id,)).fetchone()
        if not row:return
        for key,value in zip(self.vars,row[:4]): self.vars[key].set(value)
        for widget,value in ((self.address,row[4]),(self.notes,row[5])): widget.delete("1.0","end"); widget.insert("1.0",value)

    def clear_form(self):
        self.selected_id=None
        for v in self.vars.values():v.set("")
        for w in (self.address,self.notes):w.delete("1.0","end")
        for s in self.tree.selection():self.tree.selection_remove(s)

    def save(self):
        data=[v.get().strip() for v in self.vars.values()]
        if not data[0]: messagebox.showwarning("Required field","Enter a first name."); return
        extras=[self.address.get("1.0","end-1c").strip(),self.notes.get("1.0","end-1c").strip()]
        with self.connect() as db:
            if self.selected_id: db.execute("UPDATE contacts SET first_name=?,last_name=?,phone=?,email=?,address=?,notes=? WHERE id=?",(*data,*extras,self.selected_id))
            else: db.execute("INSERT INTO contacts(first_name,last_name,phone,email,address,notes) VALUES(?,?,?,?,?,?)",(*data,*extras))
        self.refresh(); messagebox.showinfo("Saved","Contact saved.")

    def delete(self):
        if not self.selected_id: messagebox.showinfo("Select a contact","Choose a contact to delete."); return
        if messagebox.askyesno("Delete contact","Delete this contact permanently?"):
            with self.connect() as db: db.execute("DELETE FROM contacts WHERE id=?",(self.selected_id,))
            self.clear_form(); self.refresh()

if __name__ == "__main__":
    AddressBook().mainloop()
