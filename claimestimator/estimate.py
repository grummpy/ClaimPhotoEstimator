"""Line-item estimate with confidence ranges (Monte Carlo over unit-cost and quantity uncertainty)."""
from __future__ import annotations

import json
import random
from dataclasses import asdict, dataclass, field
from pathlib import Path

CATALOG_PATH = Path(__file__).parent / "catalog.json"
SEVERITY_SPREAD = {"minor": 0.10, "moderate": 0.18, "severe": 0.30}


def load_catalog(path: Path | None = None) -> dict:
    data = json.loads((path or CATALOG_PATH).read_text())
    data["by_code"] = {i["code"]: i for i in data["items"]}
    return data


@dataclass
class Tag:
    photo: str
    code: str
    quantity: float
    severity: str = "moderate"  # minor | moderate | severe
    measured: bool = False  # quantity measured on site (tape/drone), not eyeballed from a photo
    note: str = ""
    source: str = "adjuster"  # adjuster | vision-suggestion


@dataclass
class Line:
    code: str
    name: str
    group: str
    unit: str
    quantity: float
    qty_low: float
    qty_high: float
    unit_low: float
    unit_high: float
    p10: float
    p50: float
    p90: float
    confidence: str
    photos: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


@dataclass
class Settings:
    overhead_pct: float = 10.0
    profit_pct: float = 10.0
    material_tax_pct: float = 6.0  # Maryland sales tax on materials; set 0 if not applicable
    deductible: float = 0.0
    runs: int = 4000
    seed: int = 11


def _tri(rng: random.Random, lo: float, hi: float, mode: float | None = None) -> float:
    if hi <= lo:
        return lo
    return rng.triangular(lo, hi, (lo + hi) / 2 if mode is None else mode)


def quantity_spread(tag: Tag, photo_quality: float) -> float:
    base = 0.05 if tag.measured else SEVERITY_SPREAD.get(tag.severity, 0.18)
    if not tag.measured:
        base += (1.0 - photo_quality) * 0.35  # worse photos -> wider range
    return min(base, 0.75)


def build_estimate(tags: list[Tag], photo_quality: dict[str, float], settings: Settings | None = None,
                   catalog: dict | None = None) -> dict:
    s = settings or Settings()
    cat = catalog or load_catalog()
    if not tags:
        raise ValueError("Tag at least one damaged item on a photo first.")
    rng = random.Random(s.seed)
    # merge tags with the same code
    merged: dict[str, list[Tag]] = {}
    for t in tags:
        if t.code not in cat["by_code"]:
            raise ValueError(f"Unknown line item code {t.code}")
        if t.quantity <= 0:
            raise ValueError(f"{t.code}: quantity must be positive")
        if t.severity not in SEVERITY_SPREAD:
            raise ValueError(f"{t.code}: severity must be minor, moderate or severe")
        merged.setdefault(t.code, []).append(t)
    lines: list[Line] = []
    samples_total = [0.0] * s.runs
    ohp = (1 + s.overhead_pct / 100) * (1 + s.profit_pct / 100)
    for code, ts in merged.items():
        item = cat["by_code"][code]
        qty = sum(t.quantity for t in ts)
        lo_q = hi_q = 0.0
        for t in ts:
            spread = quantity_spread(t, photo_quality.get(t.photo, 0.6))
            lo = t.quantity * (1 - spread)
            if item["unit"] == "EA" and t.quantity >= 1:
                lo = max(lo, 1.0)  # you cannot replace less than one whole part
            lo_q += lo
            hi_q += t.quantity * (1 + spread)
        tax = 1 + item.get("material_share", 0) * s.material_tax_pct / 100
        vals = []
        for i in range(s.runs):
            v = _tri(rng, lo_q, hi_q, qty) * _tri(rng, item["low"], item["high"]) * tax * ohp
            vals.append(v)
            samples_total[i] += v
        vals.sort()
        width = (hi_q - lo_q) / qty
        conf = "high" if width <= 0.15 else "medium" if width <= 0.45 else "low"
        notes = []
        if any(t.source == "vision-suggestion" for t in ts):
            notes.append("Includes a vision-model suggestion; confirm on site.")
        notes += [t.note for t in ts if t.note]
        lines.append(Line(code, item["name"], item["group"], item["unit"], round(qty, 2), round(lo_q, 2), round(hi_q, 2),
                          item["low"], item["high"], round(_pct(vals, 10), 2), round(_pct(vals, 50), 2),
                          round(_pct(vals, 90), 2), conf, sorted({t.photo for t in ts}), notes))
    samples_total.sort()
    totals = {"p10": round(_pct(samples_total, 10), 2), "p50": round(_pct(samples_total, 50), 2),
              "p90": round(_pct(samples_total, 90), 2)}
    net = {k: round(max(0.0, v - s.deductible), 2) for k, v in totals.items()}
    return {"status": "DRAFT - needs adjuster review", "currency": cat.get("currency", "USD"),
            "price_list": cat.get("_label", ""), "settings": asdict(s), "lines": [asdict(x) for x in lines],
            "totals_with_overhead_profit_tax": totals, "net_of_deductible": net,
            "method": "Each line samples quantity and unit cost from triangular ranges 4,000 times; P10/P50/P90 are the "
                      "10th, 50th and 90th percentiles. Quantity ranges widen for eyeballed (not measured) quantities, "
                      "more severe damage and lower photo quality."}


def _pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return 0.0
    k = (len(sorted_vals) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return sorted_vals[f] + (sorted_vals[c] - sorted_vals[f]) * (k - f)
