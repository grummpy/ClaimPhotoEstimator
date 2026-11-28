import io
from pathlib import Path

import pytest
from PIL import Image, ImageFilter

from claimestimator import claims
from claimestimator.estimate import Settings, Tag, build_estimate, load_catalog
from claimestimator.photos import analyze, find_duplicates
from claimestimator.vision import parse_suggestions

PHOTOS = Path(__file__).resolve().parents[1] / "samples" / "real-public-domain-photos"


def _bytes(name):
    return (PHOTOS / name).read_bytes()


def test_real_photo_metadata_and_edit_flag():
    r = analyze("w.jpg", _bytes("fema-44376-truck-windshield-hail-ok.jpg"))
    assert r.camera == "NIKON CORPORATION NIKON D300"
    assert r.taken and r.taken.startswith("2010:05:")
    assert any("Photoshop" in i for i in r.issues)


def test_real_low_res_photo_flagged():
    r = analyze("m.jpg", _bytes("hail-car-missouri-2001.jpg"))
    assert r.width == 640 and any("Low resolution" in i for i in r.issues)
    assert r.quality < 0.85


def test_blurred_copy_is_flagged_and_detected_as_duplicate():
    data = _bytes("missing-shingles-37056495476.jpg")
    img = Image.open(io.BytesIO(data)).filter(ImageFilter.GaussianBlur(8))
    buf = io.BytesIO()
    img.save(buf, "JPEG")
    sharp, blurry = analyze("a.jpg", data), analyze("b.jpg", buf.getvalue())
    assert any("blurry" in i.lower() or "soft" in i.lower() for i in blurry.issues)
    assert blurry.quality < sharp.quality
    assert find_duplicates([sharp, blurry])  # same scene


def test_not_an_image():
    with pytest.raises(ValueError):
        analyze("x.jpg", b"not an image")


def test_ranges_are_ordered_and_measured_is_tighter():
    q = {"p": 0.6}
    eye = build_estimate([Tag("p", "RFG-SHGL", 20, "moderate", measured=False)], q)
    meas = build_estimate([Tag("p", "RFG-SHGL", 20, "moderate", measured=True)], q)
    le, lm = eye["lines"][0], meas["lines"][0]
    assert le["p10"] < le["p50"] < le["p90"]
    assert (lm["qty_high"] - lm["qty_low"]) < (le["qty_high"] - le["qty_low"])
    assert lm["confidence"] == "high" and le["confidence"] in ("medium", "low")


def test_worse_photo_widens_range():
    good = build_estimate([Tag("p", "AUTO-PDR", 30)], {"p": 1.0})["lines"][0]
    bad = build_estimate([Tag("p", "AUTO-PDR", 30)], {"p": 0.3})["lines"][0]
    assert (bad["p90"] - bad["p10"]) > (good["p90"] - good["p10"])


def test_totals_and_deductible():
    e = build_estimate([Tag("p", "AUTO-BUMPER", 1, measured=True)], {"p": 1.0}, Settings(deductible=500))
    t, n = e["totals_with_overhead_profit_tax"], e["net_of_deductible"]
    assert n["p50"] == pytest.approx(max(0, t["p50"] - 500), abs=0.01)
    item = load_catalog()["by_code"]["AUTO-BUMPER"]
    # with 10% overhead, 10% profit and tax, the median must sit inside the scaled unit range
    assert item["low"] * 1.21 < t["p50"] < item["high"] * 1.21 * 1.06
    assert e["status"].startswith("DRAFT")


def test_bad_tags_rejected():
    with pytest.raises(ValueError):
        build_estimate([], {})
    with pytest.raises(ValueError):
        build_estimate([Tag("p", "NOPE", 1)], {})
    with pytest.raises(ValueError):
        build_estimate([Tag("p", "AUTO-PDR", -2)], {})


def test_demo_claims_end_to_end():
    for name in ("auto-hail", "roof-storm"):
        c = claims.load_demo(name)
        assert len(c["photos"]) >= 2 and c["estimate"]["lines"]
        t = c["estimate"]["totals_with_overhead_profit_tax"]
        assert t["p10"] < t["p50"] < t["p90"]


def test_path_traversal_blocked():
    c = claims.create("t")
    with pytest.raises(ValueError):
        claims.photo_bytes(c["id"], "../claim.json")
    with pytest.raises(ValueError):
        claims.load("../../etc")


def test_vision_suggestions_are_validated():
    cat = load_catalog()
    text = 'Sure: [{"code":"auto-pdr","quantity":12,"severity":"minor"},{"code":"FAKE","quantity":1},{"code":"AUTO-HOOD","quantity":0}]'
    out = parse_suggestions(text, cat)
    assert out == [{"code": "AUTO-PDR", "quantity": 12.0, "severity": "minor", "note": "", "source": "vision-suggestion"}]
