"""Local claim storage under local-data/ (gitignored)."""
from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

from .estimate import Settings, Tag, build_estimate
from .photos import PhotoReport, analyze, find_duplicates

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / "samples"


def data_dir() -> Path:
    import os

    d = Path(os.environ.get("CLAIM_DATA_DIR") or ROOT / "local-data" / "claims")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe(name: str) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).name)[:120]
    if not name or name.startswith("."):
        raise ValueError("bad file name")
    return name


def _dir(cid: str) -> Path:
    if not re.fullmatch(r"[a-f0-9]{12}", cid or ""):
        raise ValueError("bad claim id")
    d = data_dir() / cid
    if not d.exists():
        raise ValueError("claim not found")
    return d


def create(title: str, kind: str = "property") -> dict:
    cid = uuid.uuid4().hex[:12]
    d = data_dir() / cid
    (d / "photos").mkdir(parents=True)
    claim = {"id": cid, "title": title.strip() or "Untitled claim", "kind": kind, "created": time.strftime("%Y-%m-%d %H:%M"),
             "photos": {}, "tags": [], "estimate": None}
    save(claim)
    return claim


def save(claim: dict):
    (data_dir() / claim["id"] / "claim.json").write_text(json.dumps(claim, indent=1))


def load(cid: str) -> dict:
    return json.loads((_dir(cid) / "claim.json").read_text())


def list_claims() -> list[dict]:
    out = []
    for p in sorted(data_dir().glob("*/claim.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        c = json.loads(p.read_text())
        out.append({"id": c["id"], "title": c["title"], "kind": c["kind"], "created": c["created"],
                    "photos": len(c["photos"]), "tags": len(c["tags"])})
    return out


def add_photo(cid: str, name: str, data: bytes) -> dict:
    claim = load(cid)
    name = _safe(name)
    rep = analyze(name, data)
    (_dir(cid) / "photos" / name).write_bytes(data)
    claim["photos"][name] = rep.to_dict()
    reps = [PhotoReport(**p) for p in claim["photos"].values()]
    claim["duplicates"] = [list(x) for x in find_duplicates(reps)]
    save(claim)
    return claim


def photo_bytes(cid: str, name: str) -> bytes:
    path = _dir(cid) / "photos" / _safe(name)
    if not path.is_file():
        raise ValueError("photo not found")
    return path.read_bytes()


def set_tags(cid: str, tags: list[dict]) -> dict:
    claim = load(cid)
    clean = []
    for t in tags:
        if t.get("photo") not in claim["photos"]:
            raise ValueError(f"tag refers to unknown photo {t.get('photo')}")
        tag = Tag(photo=t["photo"], code=t["code"], quantity=float(t["quantity"]), severity=t.get("severity", "moderate"),
                  measured=bool(t.get("measured")), note=str(t.get("note", ""))[:300], source=t.get("source", "adjuster"))
        clean.append(tag.__dict__)
    claim["tags"] = clean
    save(claim)
    return claim


def run_estimate(cid: str, settings: dict | None = None) -> dict:
    claim = load(cid)
    st = Settings(**{k: v for k, v in (settings or {}).items() if k in Settings.__dataclass_fields__})
    quality = {n: p["quality"] for n, p in claim["photos"].items()}
    est = build_estimate([Tag(**t) for t in claim["tags"]], quality, st)
    claim["estimate"] = est
    save(claim)
    return claim


def load_demo(name: str) -> dict:
    spec = json.loads((SAMPLES / "sample-claims" / f"{name}.json").read_text())
    claim = create(spec["title"], spec["kind"])
    for p in spec["photos"]:
        claim = add_photo(claim["id"], p, (SAMPLES / "real-public-domain-photos" / p).read_bytes())
    claim = set_tags(claim["id"], spec["tags"])
    return run_estimate(claim["id"])
