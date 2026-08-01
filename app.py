import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from exif_handler import read_exif, write_exif, get_jpeg_files


class FotoToolApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("foto_tool — EXIF Editor")
        self.geometry("1000x620")
        self.resizable(True, True)

        self._files = []
        self._current_file = None
        self._exif_rows = []
        self._pending_changes = {}  # tag key → new value

        self._build_ui()

    # ── UI construction ──────────────────────────────────────────────────────

    def _build_ui(self):
        top = tk.Frame(self)
        top.pack(fill=tk.X, padx=10, pady=8)

        tk.Button(top, text="Deschide fișier", command=self._open_file).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(top, text="Deschide folder", command=self._open_folder).pack(side=tk.LEFT)

        self._path_var = tk.StringVar(value="Niciun fișier selectat")
        tk.Label(top, textvariable=self._path_var, anchor="w", fg="#555").pack(
            side=tk.LEFT, padx=10, fill=tk.X, expand=True
        )

        main = tk.PanedWindow(self, orient=tk.HORIZONTAL)
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 8))

        # Left panel — file list
        left = tk.Frame(main, width=220)
        main.add(left, minsize=160)

        tk.Label(left, text="Fișiere", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=4, pady=(4, 2))
        self._file_listbox = tk.Listbox(left, selectmode=tk.EXTENDED, activestyle="dotbox")
        self._file_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self._file_listbox.bind("<<ListboxSelect>>", self._on_file_select)

        # Right panel — EXIF table + edit area
        right = tk.Frame(main)
        main.add(right, minsize=500)

        tk.Label(right, text="Câmpuri EXIF", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=4, pady=(4, 2))

        cols = ("Grup", "Tag", "Valoare curentă", "Valoare nouă")
        self._tree = ttk.Treeview(right, columns=cols, show="headings", selectmode="browse")
        for col in cols:
            self._tree.heading(col, text=col)
        self._tree.column("Grup", width=70, anchor="center")
        self._tree.column("Tag", width=220)
        self._tree.column("Valoare curentă", width=250)
        self._tree.column("Valoare nouă", width=200)

        vsb = ttk.Scrollbar(right, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0), pady=(0, 4))
        vsb.pack(side=tk.LEFT, fill=tk.Y, pady=(0, 4))

        self._tree.bind("<Double-1>", self._on_cell_double_click)

        # Bottom bar
        bottom = tk.Frame(self)
        bottom.pack(fill=tk.X, padx=10, pady=(0, 10))

        self._status_var = tk.StringVar(value="")
        tk.Label(bottom, textvariable=self._status_var, fg="#337", anchor="w").pack(side=tk.LEFT, fill=tk.X, expand=True)

        tk.Button(bottom, text="Salvează (fișier selectat)", command=self._save_current).pack(side=tk.RIGHT, padx=(6, 0))
        tk.Button(bottom, text="Salvează bulk (toate fișierele)", command=self._save_bulk).pack(side=tk.RIGHT)

    # ── File selection ────────────────────────────────────────────────────────

    def _open_file(self):
        path = filedialog.askopenfilename(filetypes=[("JPEG", "*.jpg *.jpeg")])
        if path:
            self._load_paths([path], path)

    def _open_folder(self):
        path = filedialog.askdirectory()
        if path:
            files = get_jpeg_files(path)
            if not files:
                messagebox.showinfo("Info", "Nu s-au găsit fișiere JPEG în folderul selectat.")
                return
            self._load_paths(files, path)

    def _load_paths(self, files, display_path):
        self._files = files
        self._pending_changes = {}
        self._path_var.set(display_path)
        self._file_listbox.delete(0, tk.END)
        for f in files:
            self._file_listbox.insert(tk.END, os.path.basename(f))
        if files:
            self._file_listbox.selection_set(0)
            self._load_exif(files[0])

    def _on_file_select(self, _event):
        sel = self._file_listbox.curselection()
        if sel:
            self._load_exif(self._files[sel[0]])

    # ── EXIF display ──────────────────────────────────────────────────────────

    def _load_exif(self, filepath):
        self._current_file = filepath
        self._pending_changes = {}
        self._iid_to_key = {}
        self._exif_rows = read_exif(filepath)

        for row in self._tree.get_children():
            self._tree.delete(row)

        filled = 0
        for idx, (group, tag_id, tag_name, display) in enumerate(self._exif_rows):
            key = (group, tag_id)
            iid = str(idx)
            self._iid_to_key[iid] = key
            tag = "filled" if display else "empty"
            self._tree.insert("", tk.END, iid=iid, tags=(tag,), values=(group, tag_name, display, ""))
            if display:
                filled += 1

        self._tree.tag_configure("filled", background="")
        self._tree.tag_configure("empty", foreground="#aaa")

        self._status_var.set(
            f"{filled} câmpuri cu valoare / {len(self._exif_rows)} totale — {os.path.basename(filepath)}"
        )

    # ── Inline editing ────────────────────────────────────────────────────────

    def _on_cell_double_click(self, event):
        region = self._tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self._tree.identify_column(event.x)
        if col != "#4":  # only "Valoare nouă" column is editable
            return

        row_id = self._tree.identify_row(event.y)
        if not row_id:
            return

        x, y, width, height = self._tree.bbox(row_id, col)
        current_val = self._tree.set(row_id, "Valoare nouă")

        entry = tk.Entry(self._tree)
        entry.insert(0, current_val)
        entry.select_range(0, tk.END)
        entry.place(x=x, y=y, width=width, height=height)
        entry.focus_set()

        def confirm(_event=None):
            new_val = entry.get()
            self._tree.set(row_id, "Valoare nouă", new_val)
            # row_id is stored as "('Group', tag_id)" — look up in _exif_rows by iid
            key = self._iid_to_key.get(row_id)
            if key:
                if new_val:
                    self._pending_changes[key] = new_val
                elif key in self._pending_changes:
                    del self._pending_changes[key]
            entry.destroy()

        entry.bind("<Return>", confirm)
        entry.bind("<Escape>", lambda _: entry.destroy())
        entry.bind("<FocusOut>", confirm)

    # ── Save ─────────────────────────────────────────────────────────────────

    def _save_current(self):
        if not self._current_file:
            messagebox.showwarning("Atenție", "Niciun fișier selectat.")
            return
        if not self._pending_changes:
            messagebox.showinfo("Info", "Nicio modificare de salvat.")
            return
        changes = [(g, t, v) for (g, t), v in self._pending_changes.items()]
        try:
            dest = write_exif(self._current_file, changes)
            self._status_var.set(f"Salvat: {os.path.basename(dest)}")
            messagebox.showinfo("Succes", f"Fișier salvat:\n{dest}")
        except Exception as e:
            messagebox.showerror("Eroare", str(e))

    def _save_bulk(self):
        if not self._files:
            messagebox.showwarning("Atenție", "Niciun folder deschis.")
            return
        if not self._pending_changes:
            messagebox.showinfo("Info", "Nicio modificare de aplicat.")
            return

        changes = [(g, t, v) for (g, t), v in self._pending_changes.items()]
        saved, errors = [], []
        for filepath in self._files:
            try:
                dest = write_exif(filepath, changes)
                saved.append(os.path.basename(dest))
            except Exception as e:
                errors.append(f"{os.path.basename(filepath)}: {e}")

        msg = f"Salvate: {len(saved)} fișiere."
        if errors:
            msg += f"\nErori ({len(errors)}):\n" + "\n".join(errors)
        messagebox.showinfo("Bulk save", msg)
        self._status_var.set(f"Bulk: {len(saved)} fișiere salvate.")
