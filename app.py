import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
from PIL import ImageTk
from exif_handler import read_exif, write_exif, get_jpeg_files, get_gps_coordinates

try:
    from tkintermapview import TkinterMapView
    MAP_AVAILABLE = True
except ImportError:
    MAP_AVAILABLE = False

DEFAULT_MAP_CENTER = (45.9432, 24.9668)  # Romania
DEFAULT_MAP_ZOOM = 6


class FotoToolApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("foto_tool — EXIF Editor")
        self.geometry("1380x680")
        self.resizable(True, True)

        self._files = []
        self._current_file = None
        self._exif_rows = []
        self._pending_changes = {}   # (group, tag_id) → new string value
        self._iid_to_key = {}
        self._gps_pending = None     # (lat, lon) set via map click
        self._map_markers = []       # toate markerele active pe hartă
        self._preview_photo = None   # referință ImageTk (să nu fie garbage collected)
        self._resize_job = None

        self._build_ui()

    # ── UI construction ───────────────────────────────────────────────────────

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
        main.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 4))

        left = tk.Frame(main, width=200)
        main.add(left, minsize=140)

        tk.Label(left, text="Fișiere", font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=4, pady=(4, 2))
        self._file_listbox = tk.Listbox(left, selectmode=tk.EXTENDED, activestyle="dotbox")
        self._file_listbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self._file_listbox.bind("<<ListboxSelect>>", self._on_file_select)

        right = tk.Frame(main)
        main.add(right, minsize=500)

        # Panou previzualizare imagine — în dreapta tab-urilor
        preview_frame = tk.Frame(main, bg="#2b2b2b", width=280)
        main.add(preview_frame, minsize=150)
        self._build_preview_panel(preview_frame)

        self._notebook = ttk.Notebook(right)
        self._notebook.pack(fill=tk.BOTH, expand=True)

        self._build_exif_tab()
        self._build_map_tab()

        bottom = tk.Frame(self)
        bottom.pack(fill=tk.X, padx=10, pady=(0, 10))

        self._status_var = tk.StringVar(value="")
        tk.Label(bottom, textvariable=self._status_var, fg="#337", anchor="w").pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )
        tk.Button(bottom, text="Salvează bulk (toate fișierele)", command=self._save_bulk).pack(side=tk.RIGHT)
        tk.Button(bottom, text="Salvează (fișier selectat)", command=self._save_current).pack(
            side=tk.RIGHT, padx=(0, 6)
        )

    def _build_exif_tab(self):
        frame = tk.Frame(self._notebook)
        self._notebook.add(frame, text="  Câmpuri EXIF  ")

        cols = ("Grup", "Tag", "Valoare curentă", "Valoare nouă")
        self._tree = ttk.Treeview(frame, columns=cols, show="headings", selectmode="browse")
        for col in cols:
            self._tree.heading(col, text=col)
        self._tree.column("Grup", width=70, anchor="center")
        self._tree.column("Tag", width=220)
        self._tree.column("Valoare curentă", width=260)
        self._tree.column("Valoare nouă", width=200)

        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(4, 0), pady=4)
        vsb.pack(side=tk.LEFT, fill=tk.Y, pady=4, padx=(0, 4))

        self._tree.bind("<Double-1>", self._on_cell_double_click)

    def _build_map_tab(self):
        frame = tk.Frame(self._notebook)
        self._notebook.add(frame, text="  Locație GPS  ")

        if not MAP_AVAILABLE:
            tk.Label(
                frame, text="tkintermapview nu este instalat.\nRulează: pip install tkintermapview"
            ).pack(expand=True)
            return

        info_bar = tk.Frame(frame)
        info_bar.pack(fill=tk.X, padx=6, pady=(6, 2))

        tk.Label(info_bar, text="Coordonate:", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
        self._coords_var = tk.StringVar(value="—")
        tk.Label(info_bar, textvariable=self._coords_var, fg="#444").pack(side=tk.LEFT, padx=8)

        self._gps_status_var = tk.StringVar(value="")
        tk.Label(info_bar, textvariable=self._gps_status_var, fg="#080").pack(side=tk.LEFT, padx=8)

        tk.Button(info_bar, text="Șterge locație setată", command=self._clear_gps).pack(side=tk.RIGHT)

        tk.Label(
            frame,
            text="Click pe hartă pentru a seta/schimba locația.",
            fg="#888",
            font=("Segoe UI", 8),
        ).pack(anchor="w", padx=6)

        self._map = TkinterMapView(frame, corner_radius=0)
        self._map.pack(fill=tk.BOTH, expand=True, padx=4, pady=(2, 4))
        self._map.set_position(*DEFAULT_MAP_CENTER)
        self._map.set_zoom(DEFAULT_MAP_ZOOM)
        self._map.add_left_click_map_command(self._on_map_click)

    def _build_preview_panel(self, parent):
        tk.Label(parent, text="Previzualizare", font=("Segoe UI", 9, "bold"),
                 bg="#2b2b2b", fg="#cccccc").pack(anchor="w", padx=6, pady=(4, 2))
        self._preview_label = tk.Label(parent, bg="#2b2b2b", cursor="crosshair")
        self._preview_label.pack(fill=tk.BOTH, expand=True, padx=4, pady=(0, 4))
        self._preview_label.bind("<Configure>", self._on_preview_resize)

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
        self._path_var.set(display_path)
        self._file_listbox.delete(0, tk.END)
        for f in files:
            self._file_listbox.insert(tk.END, os.path.basename(f))
        if files:
            self._file_listbox.selection_set(0)
            self._load_exif(files[0])
            self._update_map([files[0]])

    def _get_selected_files(self):
        sel = self._file_listbox.curselection()
        return [self._files[i] for i in sel] if sel else []

    def _on_file_select(self, _event):
        sel = self._file_listbox.curselection()
        if not sel:
            return
        self._load_exif(self._files[sel[0]])
        self._update_map([self._files[i] for i in sel])

    # ── EXIF display ──────────────────────────────────────────────────────────

    def _load_exif(self, filepath):
        self._current_file = filepath
        self._load_preview(filepath)
        self._pending_changes = {}
        self._gps_pending = None
        self._exif_rows = read_exif(filepath)

        for row in self._tree.get_children():
            self._tree.delete(row)

        self._iid_to_key = {}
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

    # ── Image preview ─────────────────────────────────────────────────────────

    def _load_preview(self, filepath):
        self._current_file = filepath
        self._render_preview()

    def _on_preview_resize(self, _event):
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(80, self._render_preview)

    def _render_preview(self):
        if not self._current_file:
            return
        w = self._preview_label.winfo_width()
        h = self._preview_label.winfo_height()
        if w < 2 or h < 2:
            return
        try:
            from PIL import Image
            img = Image.open(self._current_file)
            img.thumbnail((w, h), Image.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(img)
            self._preview_label.config(image=self._preview_photo)
        except Exception:
            self._preview_label.config(image="")

    # ── Map ───────────────────────────────────────────────────────────────────

    def _update_map(self, filepaths):
        if not MAP_AVAILABLE:
            return

        self._clear_map_markers()
        self._gps_pending = None

        coords_list = []
        for fp in filepaths:
            c = get_gps_coordinates(fp)
            if c:
                coords_list.append((c, os.path.basename(fp)))

        if not coords_list:
            self._map.set_position(*DEFAULT_MAP_CENTER)
            self._map.set_zoom(DEFAULT_MAP_ZOOM)
            self._coords_var.set("—")
            n = len(filepaths)
            label = "Fără GPS" if n == 1 else f"0 / {n} fișiere cu GPS"
            self._gps_status_var.set(f"{label} — click pe hartă pentru a seta")
            return

        show_labels = len(coords_list) > 1
        for (lat, lon), name in coords_list:
            m = self._map.set_marker(lat, lon, text=name if show_labels else "")
            self._map_markers.append(m)

        if len(coords_list) == 1:
            lat, lon = coords_list[0][0]
            self._map.set_position(lat, lon)
            self._map.set_zoom(13)
            self._coords_var.set(f"{lat:.6f}, {lon:.6f}")
            self._gps_status_var.set("GPS din fișier")
        else:
            lats = [c[0][0] for c in coords_list]
            lons = [c[0][1] for c in coords_list]
            padding = 0.01
            self._map.fit_bounding_box(
                (max(lats) + padding, min(lons) - padding),
                (min(lats) - padding, max(lons) + padding),
            )
            total = len(filepaths)
            with_gps = len(coords_list)
            self._coords_var.set(f"{with_gps} / {total} cu GPS")
            self._gps_status_var.set("Click pe hartă pentru a seta o locație comună")

    def _on_map_click(self, coords):
        lat, lon = coords
        self._clear_map_markers()
        m = self._map.set_marker(lat, lon, text="Locație nouă")
        self._map_markers.append(m)
        self._gps_pending = (lat, lon)
        self._coords_var.set(f"{lat:.6f}, {lon:.6f}")
        self._gps_status_var.set("Locație setată manual (nesalvată)")

    def _clear_map_markers(self):
        for m in self._map_markers:
            try:
                m.delete()
            except Exception:
                pass
        self._map_markers = []

    def _clear_gps(self):
        self._gps_pending = None
        self._update_map(self._get_selected_files())

    # ── Inline editing ────────────────────────────────────────────────────────

    def _on_cell_double_click(self, event):
        region = self._tree.identify_region(event.x, event.y)
        if region != "cell":
            return
        col = self._tree.identify_column(event.x)
        if col != "#4":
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
        if not self._pending_changes and self._gps_pending is None:
            messagebox.showinfo("Info", "Nicio modificare de salvat.")
            return
        changes = [(g, t, v) for (g, t), v in self._pending_changes.items()]
        try:
            dest = write_exif(self._current_file, changes, gps_coords=self._gps_pending)
            self._status_var.set(f"Salvat: {os.path.basename(dest)}")
            self._gps_status_var.set("GPS salvat")
            messagebox.showinfo("Succes", f"Fișier salvat:\n{dest}")
        except Exception as e:
            messagebox.showerror("Eroare", str(e))

    def _save_bulk(self):
        if not self._files:
            messagebox.showwarning("Atenție", "Niciun folder deschis.")
            return
        if not self._pending_changes and self._gps_pending is None:
            messagebox.showinfo("Info", "Nicio modificare de aplicat.")
            return

        changes = [(g, t, v) for (g, t), v in self._pending_changes.items()]
        saved, errors = [], []
        for filepath in self._files:
            try:
                dest = write_exif(filepath, changes, gps_coords=self._gps_pending)
                saved.append(os.path.basename(dest))
            except Exception as e:
                errors.append(f"{os.path.basename(filepath)}: {e}")

        msg = f"Salvate: {len(saved)} fișiere."
        if errors:
            msg += f"\nErori ({len(errors)}):\n" + "\n".join(errors)
        messagebox.showinfo("Bulk save", msg)
        self._status_var.set(f"Bulk: {len(saved)} fișiere salvate.")
