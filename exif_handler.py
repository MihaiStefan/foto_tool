import os
import piexif
from PIL import Image

EXIF_GROUPS = ["0th", "Exif", "GPS", "Interop", "1st"]

_GROUP_TO_IFD = {
    "0th": piexif.ImageIFD,
    "Exif": piexif.ExifIFD,
    "GPS": piexif.GPSIFD,
    "Interop": piexif.InteropIFD,
    "1st": piexif.ImageIFD,
}

def _build_tag_map():
    mapping = {}
    for group, ifd_obj in _GROUP_TO_IFD.items():
        for name, tag_id in vars(ifd_obj).items():
            if isinstance(tag_id, int) and not name.startswith("_"):
                mapping[(group, tag_id)] = name
    return mapping

TAG_MAP = _build_tag_map()


def _decode_value(value):
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8").rstrip("\x00")
        except UnicodeDecodeError:
            return value.hex()
    if isinstance(value, tuple):
        if len(value) == 2 and all(isinstance(x, int) for x in value):
            return f"{value[0]}/{value[1]}"
        return str(value)
    return str(value)


def read_exif(filepath):
    """Return list of (group, tag_id, tag_name, display_value) for all known EXIF fields.
    Fields missing from the file are included with an empty display value."""
    try:
        exif_dict = piexif.load(filepath)
    except Exception:
        exif_dict = {}

    existing = {}
    for group in EXIF_GROUPS:
        ifd = exif_dict.get(group, {})
        if isinstance(ifd, dict):
            for tag_id, raw_value in ifd.items():
                existing[(group, tag_id)] = _decode_value(raw_value)

    rows = []
    for (group, tag_id), tag_name in sorted(TAG_MAP.items(), key=lambda x: (x[0][0], x[1])):
        display = existing.get((group, tag_id), "")
        rows.append((group, tag_id, tag_name, display))
    return rows


def write_exif(src_filepath, changes):
    """
    Write modified EXIF to a new file with _edited suffix.
    changes: list of (group, tag_id, new_display_value)
    Returns path of the saved file.
    """
    try:
        exif_dict = piexif.load(src_filepath)
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "Interop": {}, "1st": {}}

    for group, tag_id, new_value in changes:
        ifd = exif_dict.get(group, {})
        original = ifd.get(tag_id)
        encoded = _encode_value(new_value, original)
        exif_dict[group][tag_id] = encoded

    exif_bytes = piexif.dump(exif_dict)

    base, ext = os.path.splitext(src_filepath)
    dest_filepath = f"{base}_edited{ext}"

    img = Image.open(src_filepath)
    img.save(dest_filepath, exif=exif_bytes)
    return dest_filepath


def _encode_value(new_str, original):
    """Convert string input back to the type expected by piexif."""
    if isinstance(original, bytes):
        return new_str.encode("utf-8")
    if isinstance(original, tuple) and len(original) == 2:
        if "/" in new_str:
            parts = new_str.split("/")
            try:
                return (int(parts[0]), int(parts[1]))
            except ValueError:
                pass
        try:
            return (int(new_str), 1)
        except ValueError:
            return original
    if isinstance(original, int):
        try:
            return int(new_str)
        except ValueError:
            return original
    return new_str.encode("utf-8")


def get_jpeg_files(path):
    """Return list of JPEG file paths from a file or folder."""
    if os.path.isfile(path):
        if path.lower().endswith((".jpg", ".jpeg")):
            return [path]
        return []
    files = []
    for entry in os.scandir(path):
        if entry.is_file() and entry.name.lower().endswith((".jpg", ".jpeg")):
            files.append(entry.path)
    return sorted(files)
