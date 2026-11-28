# Claim Photo Estimator

![icon](assets/icon.png)

Upload photos of **storm or auto damage**, tag what's damaged, and get a **draft line-item estimate with confidence ranges** (P10 / P50 / P90) plus a photo-quality and metadata check, ready for an adjuster to review. Every estimate is marked **DRAFT - needs adjuster review**.

## Quick start

You need Python 3.10 or newer ([python.org](https://www.python.org/downloads/)).

1. Download this repo (green **Code** button > **Download ZIP**, then unzip) or `git clone` it.
2. Double-click the launcher:
   - **Mac:** `Launch Claim Photo Estimator.command`. The first time, right-click it and choose **Open** (macOS blocks unsigned scripts on a plain double-click). If it won't run, open Terminal in the folder and run `chmod +x "Launch Claim Photo Estimator.command"`.
   - **Windows:** `Launch Claim Photo Estimator.bat`
   - **Linux:** `./launch.sh` (or install `claimestimator.desktop` in `~/.local/share/applications`)
3. The first run creates a private `.venv` and installs Pillow. Your browser opens the app at `http://127.0.0.1:8734` (the next free port if that one is busy). It only listens on your own computer.

Command line instead: `python -m claimestimator serve` (add `--port N` or `--no-browser`).

The icon is in `assets/` (`icon.png`, `icon-1024.png`, `icon.icns` for Mac, `icon.ico` for Windows, `icon.svg`); rebuild it with `python scripts/make_icon.py` (needs Pillow).

## What it does

- **Photo checks:** EXIF capture date, camera and GPS; editing software (for example Photoshop) flagged; sharpness, brightness and contrast scores; low-resolution, blurry and dark warnings; near-duplicate detection (perceptual hash).
- **Estimate:** each damage tag picks a catalog line item with a quantity and severity. A Monte Carlo run over quantity and unit-cost ranges gives P10/P50/P90 per line and total. Ranges widen for eyeballed quantities, high severity and poor photos. Applies overhead and profit, Maryland 6% sales tax on materials, and the deductible.
- **Optional vision suggestions:** if you set up an OpenAI-compatible endpoint, it suggests damage tags from the photos for you to accept or reject. Copy `config.example.json` to `config.local.json`; the API key is read from the environment variable it names (default `OPENAI_API_KEY`), never stored in a file. Off by default; the app works fully without it.
- Claims are saved in `local-data/claims/` (git-ignored) or `CLAIM_DATA_DIR`.

Command line: `python -m claimestimator demo --name roof-storm` and `python -m claimestimator check photo1.jpg photo2.jpg`.

## Real versus sample data

| Data | What it is |
|---|---|
| `samples/real-public-domain-photos/` | **Real** damage photos (hail-damaged cars, a FEMA truck windshield, missing shingles, a FEMA roof, a missing bumper) from Wikimedia Commons, public domain or CC0. Sources in `SOURCES.md`. |
| `claimestimator/catalog.json` | **SAMPLE** price ranges (20 items) for demonstration only. Replace them with your company's regional price list (Xactimate, CCC or Mitchell export) before using estimates for anything real. |
| `samples/sample-claims/` | **SAMPLE** damage tags for the demo claims. |

Demo totals with the sample catalog: auto hail P50 about $6.9k (P10 $5.9k to P90 $8.1k); roof storm P50 about $15.5k (P10 $13.7k to P90 $17.5k).

## Limits

This drafts an estimate for review; it doesn't replace an inspection or an adjuster. Photo-quality and edit flags are heuristics, not fraud determinations.

## Tests

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt pytest ruff
ruff check . && pytest -q            # 16 tests
OFFLINE_ONLY=1 pytest -q             # skips anything that touches the network
```

GitHub Actions runs ruff and the offline tests on every push.

The Mac `.command` launcher was written and checked for syntax but was not run on a real Mac; the Linux launcher was run end to end.

## License

MIT. Sample photos keep their public-domain or CC0 status.
