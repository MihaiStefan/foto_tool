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


# ── Value decoding ────────────────────────────────────────────────────────────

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


# ── GPS helpers ───────────────────────────────────────────────────────────────

def _rational_to_float(r):
    if isinstance(r, tuple) and len(r) == 2 and r[1] != 0:
        return r[0] / r[1]
    return float(r)


def _dms_to_decimal(dms, ref):
    d = _rational_to_float(dms[0])
    m = _rational_to_float(dms[1])
    s = _rational_to_float(dms[2])
    decimal = d + m / 60 + s / 3600
    if isinstance(ref, bytes):
        ref = ref.decode()
    if ref in ("S", "W"):
        decimal = -decimal
    return decimal


def _decimal_to_dms_tuple(decimal):
    decimal = abs(decimal)
    d = int(decimal)
    m = int((decimal - d) * 60)
    s = (decimal - d - m / 60) * 3600
    return ((d, 1), (m, 1), (int(s * 10000), 10000))


def get_gps_coordinates(filepath):
    """Returns (lat, lon) as decimal floats, or None if GPS data is missing."""
    try:
        exif_dict = piexif.load(filepath)
    except Exception:
        return None

    gps = exif_dict.get("GPS", {})
    if not gps:
        return None

    lat_dms = gps.get(piexif.GPSIFD.GPSLatitude)
    lat_ref = gps.get(piexif.GPSIFD.GPSLatitudeRef)
    lon_dms = gps.get(piexif.GPSIFD.GPSLongitude)
    lon_ref = gps.get(piexif.GPSIFD.GPSLongitudeRef)

    if not all([lat_dms, lat_ref, lon_dms, lon_ref]):
        return None

    try:
        lat = _dms_to_decimal(lat_dms, lat_ref)
        lon = _dms_to_decimal(lon_dms, lon_ref)
        return (lat, lon)
    except Exception:
        return None


# ── Core EXIF read / write ────────────────────────────────────────────────────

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


def write_exif(src_filepath, changes, gps_coords=None):
    """
    Write modified EXIF to a new file with _edited suffix.
    changes: list of (group, tag_id, new_display_value)
    gps_coords: optional (lat, lon) floats to write GPS fields
    Returns path of the saved file.
    """
    try:
        exif_dict = piexif.load(src_filepath)
    except Exception:
        exif_dict = {"0th": {}, "Exif": {}, "GPS": {}, "Interop": {}, "1st": {}}

    for group in EXIF_GROUPS:
        if not isinstance(exif_dict.get(group), dict):
            exif_dict[group] = {}

    for group, tag_id, new_value in changes:
        original = exif_dict[group].get(tag_id)
        exif_dict[group][tag_id] = _encode_value(new_value, original)

    if gps_coords is not None:
        lat, lon = gps_coords
        exif_dict["GPS"][piexif.GPSIFD.GPSLatitudeRef] = b"N" if lat >= 0 else b"S"
        exif_dict["GPS"][piexif.GPSIFD.GPSLatitude] = _decimal_to_dms_tuple(lat)
        exif_dict["GPS"][piexif.GPSIFD.GPSLongitudeRef] = b"E" if lon >= 0 else b"W"
        exif_dict["GPS"][piexif.GPSIFD.GPSLongitude] = _decimal_to_dms_tuple(lon)

    exif_bytes = piexif.dump(exif_dict)

    base, ext = os.path.splitext(src_filepath)
    dest_filepath = f"{base}_edited{ext}"

    img = Image.open(src_filepath)
    img.save(dest_filepath, exif=exif_bytes)
    return dest_filepath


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
