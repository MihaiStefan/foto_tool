# foto_tool — Project Specification

## Purpose
A Windows desktop application for viewing and editing EXIF metadata embedded in JPEG image files.
Supports both individual file editing and bulk editing across an entire folder.

## Input
- Path to a single `.jpg` / `.jpeg` file
- Path to a folder (processes all JPEG files found directly inside it, non-recursive)

## Output
- A copy of the original file with the `_edited` suffix (e.g. `photo.jpg` → `photo_edited.jpg`)
- The original file is never modified

## Supported Format
- **JPEG / JPG** — full EXIF read and write
- RAW, PNG, and other formats are out of scope

## Python Modules

| Module | Role | Install |
|---|---|---|
| `tkinter` | GUI framework | built-in |
| `Pillow` | Image I/O, writing JPEG with new EXIF bytes | `pip install Pillow` |
| `piexif` | Full EXIF read/write for JPEG | `pip install piexif` |
| `tkintermapview` | Embedded interactive map widget (OpenStreetMap) | `pip install tkintermapview` |

## File Structure

```
foto_tool/
├── description.md        # this file (English)
├── description_ro.md     # same content in Romanian
├── requirements.txt      # pip dependencies
├── main.py               # entry point — launches the app
├── app.py                # Tkinter UI logic (window, layout, events)
└── exif_handler.py       # EXIF read/write logic, GPS helpers (no UI dependency)
```

## EXIF Fields
All known EXIF tags are displayed, even if absent from the file (shown in grey).
Fields are grouped into standard IFD sections: `0th` (image), `Exif` (photo), `GPS`, `Interop`, `1st`.
Tag names and IDs are resolved dynamically via `piexif` IFD objects.

---

## Interface

The application window is divided into three areas:

### Top Bar
- **"Deschide fișier"** — opens a file picker dialog filtered to JPEG files; loads a single file
- **"Deschide folder"** — opens a folder picker; scans for all JPEG files inside (non-recursive)
- Current path label showing the active file or folder

### Left Panel — File List
A scrollable listbox showing the filenames of all loaded JPEG files.
- Supports **multi-selection** (Ctrl+click, Shift+click)
- Clicking a file loads its EXIF data in the right panel
- Selecting multiple files updates the GPS map to show all their locations simultaneously

### Right Panel — Tabbed View

#### Tab 1: "Câmpuri EXIF" (EXIF Fields)
A four-column table:

| Column | Description |
|---|---|
| Grup | IFD group the tag belongs to (`0th`, `Exif`, `GPS`, etc.) |
| Tag | Human-readable tag name (e.g. `DateTime`, `GPSLatitude`) |
| Valoare curentă | Current value read from the file (empty if tag is absent) |
| Valoare nouă | Editable field — double-click to enter a new value |

- **Double-click** on the "Valoare nouă" cell to open an inline text editor
- Press **Enter** or click away to confirm; **Escape** to cancel
- Tags with no current value are shown in grey — they can still be filled in to add new metadata

#### Tab 2: "Locație GPS" (GPS Location)
An interactive map powered by `tkintermapview` (OpenStreetMap tiles, requires internet).

**Single file selected:**
- If the file has GPS data → the map centers on the location and places a marker
- If the file has no GPS data → the map defaults to a view of Romania with a prompt to set a location

**Multiple files selected:**
- A marker is placed for each file that has GPS coordinates, labelled with the filename
- The map auto-fits its bounding box to show all markers at once
- A counter shows how many of the selected files have GPS (e.g. `3 / 7 cu GPS`)

**Setting a location manually:**
- Click anywhere on the map to place a "Locație nouă" marker
- The coordinates are shown in the info bar and marked as unsaved
- This location will be written to the EXIF of any file saved afterwards

**"Șterge locație setată"** button — removes the manually placed marker and restores the original file markers.

### Bottom Bar
- Status label — shows current file info, save results, or GPS state
- **"Salvează (fișier selectat)"** — writes the pending changes (EXIF edits + GPS if set) to a `_edited` copy of the currently active file
- **"Salvează bulk (toate fișierele)"** — applies the same pending changes to every file in the loaded list, creating a `_edited` copy of each

## Known Limitations
- Does not support RAW files
- Map tiles require an active internet connection
- Bulk save applies the same GPS location to all files (intentional for batch geo-tagging)
- Writing complex EXIF types (multi-rational GPS tuples) via the text editor is not validated — use the map tab for GPS instead
