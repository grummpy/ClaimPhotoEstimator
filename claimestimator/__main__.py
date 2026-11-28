"""CLI: `python -m claimestimator serve`, `python -m claimestimator check photo.jpg ...`, `python -m claimestimator demo`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .photos import analyze, find_duplicates


def main(argv=None):
    ap = argparse.ArgumentParser(prog="claimestimator")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int)
    s.add_argument("--no-browser", action="store_true")
    c = sub.add_parser("check", help="photo quality and metadata checks")
    c.add_argument("photos", nargs="+")
    d = sub.add_parser("demo", help="build the bundled SAMPLE claims and print their estimates")
    d.add_argument("--name", default="auto-hail", choices=["auto-hail", "roof-storm"])
    a = ap.parse_args(argv)
    if a.cmd in (None, "serve"):
        from .server import build_app
        from .webcore import serve
        serve(build_app(), "Claim Photo Estimator", 8734, open_browser=not getattr(a, "no_browser", False),
              port=getattr(a, "port", None))
        return 0
    if a.cmd == "check":
        reps = [analyze(Path(p).name, Path(p).read_bytes()) for p in a.photos]
        for r in reps:
            print(f"{r.name}: {r.width}x{r.height}, quality {r.quality}, taken {r.taken or 'unknown'}, camera {r.camera or 'unknown'}")
            for i in r.issues:
                print("   -", i)
        for x, y, dist in find_duplicates(reps):
            print(f"Possible duplicate: {x} and {y} (distance {dist})")
        return 0
    from .claims import load_demo
    claim = load_demo(a.name)
    est = claim["estimate"]
    print(f"{claim['title']}  [{est['status']}]")
    for ln in est["lines"]:
        print(f"  {ln['code']:12} {ln['quantity']:>7g} {ln['unit']:4} ${ln['p10']:>9,.0f} – ${ln['p90']:>9,.0f} (likely ${ln['p50']:,.0f}, {ln['confidence']})")
    t = est["totals_with_overhead_profit_tax"]
    print(f"  TOTAL        ${t['p10']:,.0f} – ${t['p90']:,.0f} (likely ${t['p50']:,.0f})")
    print("  Note: SAMPLE price list and SAMPLE tags; see README.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
