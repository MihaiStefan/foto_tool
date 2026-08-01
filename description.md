# foto_tool — Specificații proiect

## Scop
Unealtă desktop (Windows) pentru vizualizarea și editarea datelor EXIF din fișiere JPEG.
Permite editarea individuală a unui fișier sau editarea în bulk a unui folder întreg.

## Input
- Cale către un fișier `.jpg` / `.jpeg` individual
- Cale către un folder (procesează toate JPEG-urile din el, non-recursiv)

## Output
- Copie a fișierului original cu sufixul `_edited` (ex: `foto.jpg` → `foto_edited.jpg`)
- Originalul rămâne nemodificat

## Interfață
GUI desktop cu **Tkinter** (inclusă în Python, fără dependențe externe pentru UI).

### Funcționalități UI:
- Selector de fișier / folder (file dialog)
- Tabel cu toate câmpurile EXIF disponibile și valorile lor curente
- Editare individuală: modifici un câmp pentru fișierul selectat
- Editare bulk: selectezi mai multe fișiere și aplici același câmp tuturor
- Buton Save / Apply

## Module Python

| Modul | Rol | Instalare |
|---|---|---|
| `tkinter` | GUI | built-in |
| `Pillow` | Deschidere imagini, citire EXIF de bază | `pip install Pillow` |
| `piexif` | Citire și scriere completă EXIF în JPEG | `pip install piexif` |

## Structură fișiere

```
foto_tool/
├── description.md       # acest fișier
├── requirements.txt     # dependențe pip
├── main.py              # entry point, lansează aplicația
├── app.py               # logica principală Tkinter (fereastră, layout)
└── exif_handler.py      # citire / scriere EXIF (izolat de UI)
```

## Format suportat
- **JPEG / JPG** — citire și scriere EXIF completă
- Alte formate: excluse din scope

## Câmpuri EXIF
Toate câmpurile disponibile în fișier, citite dinamic cu `piexif`.
Grupate pe categorii standard: `Image`, `Photo`, `GPS`, `Interop`.

## Limitări cunoscute
- Nu suportă fișiere RAW
- La editare bulk, fiecare fișier din folder primește copia `_edited`
