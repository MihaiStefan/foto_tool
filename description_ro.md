# foto_tool — Specificații proiect

## Scop
Aplicație desktop Windows pentru vizualizarea și editarea metadatelor EXIF din fișiere JPEG.
Suportă atât editarea individuală a unui fișier, cât și editarea în bulk a unui folder întreg.

## Input
- Cale către un fișier `.jpg` / `.jpeg` individual
- Cale către un folder (procesează toate fișierele JPEG găsite direct în el, non-recursiv)

## Output
- O copie a fișierului original cu sufixul `_edited` (ex: `foto.jpg` → `foto_edited.jpg`)
- Fișierul original nu este niciodată modificat

## Format suportat
- **JPEG / JPG** — citire și scriere EXIF completă
- Fișierele RAW, PNG și alte formate sunt în afara scopului proiectului

## Module Python

| Modul | Rol | Instalare |
|---|---|---|
| `tkinter` | Framework GUI | built-in |
| `Pillow` | I/O imagini, scriere JPEG cu noii bytes EXIF | `pip install Pillow` |
| `piexif` | Citire/scriere completă EXIF pentru JPEG | `pip install piexif` |
| `tkintermapview` | Widget hartă interactivă embeddată (OpenStreetMap) | `pip install tkintermapview` |

## Structură fișiere

```
foto_tool/
├── description.md        # specificații în engleză
├── description_ro.md     # același conținut în română (acest fișier)
├── requirements.txt      # dependențe pip
├── main.py               # entry point — lansează aplicația
├── app.py                # logica UI Tkinter (fereastră, layout, evenimente)
└── exif_handler.py       # logica EXIF citire/scriere, helpere GPS (fără dependență de UI)
```

## Câmpuri EXIF
Toate tag-urile EXIF cunoscute sunt afișate, chiar dacă lipsesc din fișier (afișate în gri).
Câmpurile sunt grupate în secțiuni IFD standard: `0th` (imagine), `Exif` (foto), `GPS`, `Interop`, `1st`.
Numele și ID-urile tag-urilor sunt rezolvate dinamic prin obiectele IFD din `piexif`.

---

## Interfață

Fereastra aplicației este împărțită în trei zone:

### Bara de sus
- **"Deschide fișier"** — deschide un dialog de selectare filtrat pe fișiere JPEG; încarcă un singur fișier
- **"Deschide folder"** — deschide un dialog de selectare folder; scanează toate fișierele JPEG din interior (non-recursiv)
- Etichetă cu calea activă — afișează fișierul sau folderul curent încărcat

### Panoul stâng — Lista de fișiere
Un listbox cu scroll care afișează numele tuturor fișierelor JPEG încărcate.
- Suportă **selecție multiplă** (Ctrl+click, Shift+click)
- Click pe un fișier încarcă datele EXIF în panoul din dreapta
- Selectarea mai multor fișiere actualizează harta GPS pentru a afișa simultan toate locațiile lor

### Panoul drept — Vizualizare cu tab-uri

#### Tab 1: "Câmpuri EXIF"
Un tabel cu patru coloane:

| Coloană | Descriere |
|---|---|
| Grup | Grupul IFD căruia îi aparține tag-ul (`0th`, `Exif`, `GPS`, etc.) |
| Tag | Numele human-readable al tag-ului (ex: `DateTime`, `GPSLatitude`) |
| Valoare curentă | Valoarea citită din fișier (goală dacă tag-ul lipsește) |
| Valoare nouă | Câmp editabil — dublu-click pentru a introduce o valoare nouă |

- **Dublu-click** pe celula "Valoare nouă" deschide un editor text inline
- Apasă **Enter** sau click în altă parte pentru a confirma; **Escape** pentru a anula
- Tag-urile fără valoare curentă sunt afișate în gri — pot fi completate pentru a adăuga metadate noi

#### Tab 2: "Locație GPS"
O hartă interactivă bazată pe `tkintermapview` (tiles OpenStreetMap, necesită internet).

**Un singur fișier selectat:**
- Dacă fișierul are date GPS → harta se centrează pe locație și plasează un marker
- Dacă fișierul nu are date GPS → harta afișează implicit România, cu un mesaj de invitație să setezi locația

**Mai multe fișiere selectate:**
- Un marker este plasat pentru fiecare fișier care are coordonate GPS, etichetat cu numele fișierului
- Harta se auto-ajustează pe bounding box pentru a afișa toți markerii deodată
- Un contor arată câte dintre fișierele selectate au GPS (ex: `3 / 7 cu GPS`)

**Setarea manuală a unei locații:**
- Click oriunde pe hartă plasează un marker "Locație nouă"
- Coordonatele sunt afișate în bara de informații și marcate ca nesalvate
- Această locație va fi scrisă în EXIF-ul oricărui fișier salvat ulterior

**Butonul "Șterge locație setată"** — elimină marker-ul plasat manual și restaurează markerii originali ai fișierelor.

### Bara de jos
- Etichetă de status — afișează informații despre fișierul curent, rezultatele salvării sau starea GPS
- **"Salvează (fișier selectat)"** — scrie modificările în așteptare (editări EXIF + GPS dacă e setat) într-o copie `_edited` a fișierului activ curent
- **"Salvează bulk (toate fișierele)"** — aplică aceleași modificări în așteptare tuturor fișierelor din lista încărcată, creând câte o copie `_edited` pentru fiecare

## Limitări cunoscute
- Nu suportă fișiere RAW
- Tiles-urile hărții necesită conexiune activă la internet
- Salvarea bulk aplică aceeași locație GPS tuturor fișierelor (intenționat pentru geo-tagging în masă)
- Scrierea tipurilor EXIF complexe (tupluri GPS multi-raționale) prin editorul text nu este validată — folosește tab-ul hartă pentru GPS
