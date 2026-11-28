"""Photo checks with Pillow: metadata, sharpness, exposure, resolution and near-duplicates."""
from __future__ import annotations

import io
from dataclasses import asdict, dataclass, field

from PIL import ExifTags, Image, ImageFilter, ImageOps, ImageStat

GPS_TAG = 34853
TAGS = {v: k for k, v in ExifTags.TAGS.items()}


@dataclass
class PhotoReport:
    name: str
    width: int
    height: int
    megapixels: float
    taken: str | None
    camera: str | None
    software: str | None
    has_gps: bool
    sharpness: float
    brightness: float
    contrast: float
    dhash: str
    quality: float  # 0..1
    issues: list[str] = field(default_factory=list)

    def to_dict(self):
        return asdict(self)


def _dhash(img: Image.Image, size: int = 8) -> str:
    g = img.convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(g.tobytes())
    bits = 0
    for r in range(size):
        for c in range(size):
            bits = (bits << 1) | (px[r * (size + 1) + c] > px[r * (size + 1) + c + 1])
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def analyze(name: str, data: bytes) -> PhotoReport:
    try:
        raw = Image.open(io.BytesIO(data))
        raw.load()
    except Exception as exc:
        raise ValueError(f"{name}: not a readable image ({exc})") from exc
    exif = raw.getexif()
    img = ImageOps.exif_transpose(raw).convert("RGB")
    w, h = img.size
    taken = None
    try:
        sub = exif.get_ifd(0x8769)
        taken = sub.get(TAGS["DateTimeOriginal"]) or exif.get(TAGS["DateTime"])
    except Exception:
        taken = exif.get(TAGS["DateTime"])
    make, model = exif.get(TAGS["Make"]), exif.get(TAGS["Model"])
    camera = " ".join(str(x).strip() for x in (make, model) if x) or None
    software = exif.get(TAGS["Software"])
    has_gps = bool(exif.get(GPS_TAG))
    # sharpness: variance of an edge-filtered, size-normalized grayscale copy
    small = img.convert("L")
    if max(small.size) > 1024:
        small.thumbnail((1024, 1024))
    edges = small.filter(ImageFilter.FIND_EDGES)
    sharp = ImageStat.Stat(edges).var[0]
    st = ImageStat.Stat(small)
    bright, contrast = st.mean[0], st.stddev[0]
    mp = round(w * h / 1e6, 2)
    issues = []
    q = 1.0
    if mp < 1.0:
        issues.append(f"Low resolution ({w}x{h}); fine detail like hail dents may not be measurable.")
        q -= 0.25
    if sharp < 60:
        issues.append("Looks blurry; ask for a steadier, closer shot.")
        q -= 0.3
    elif sharp < 150:
        issues.append("Slightly soft focus.")
        q -= 0.1
    if bright < 50:
        issues.append("Too dark.")
        q -= 0.2
    elif bright > 220:
        issues.append("Overexposed.")
        q -= 0.2
    if contrast < 25:
        issues.append("Very low contrast (fog, glare or flat light).")
        q -= 0.1
    if not taken:
        issues.append("No capture date in the photo metadata; confirm the loss date another way.")
        q -= 0.05
    if software and any(s in str(software).lower() for s in ("photoshop", "lightroom", "gimp", "snapseed", "picsart")):
        issues.append(f"Edited with {software}; request the original file for the claim record.")
        q -= 0.1
    return PhotoReport(name, w, h, mp, str(taken) if taken else None, camera, str(software) if software else None,
                       has_gps, round(sharp, 1), round(bright, 1), round(contrast, 1), _dhash(img),
                       round(max(0.05, min(1.0, q)), 2), issues)


def find_duplicates(reports: list[PhotoReport], max_distance: int = 5) -> list[tuple[str, str, int]]:
    out = []
    for i, a in enumerate(reports):
        for b in reports[i + 1:]:
            d = hamming(a.dhash, b.dhash)
            if d <= max_distance:
                out.append((a.name, b.name, d))
    return out


def thumbnail_jpeg(data: bytes, size: int = 360) -> bytes:
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((size, size))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()
