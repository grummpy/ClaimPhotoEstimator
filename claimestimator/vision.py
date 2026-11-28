"""Optional: ask an OpenAI-compatible vision model to SUGGEST line items for a photo.

Off by default. Configure in config.local.json (gitignored):
  {"vision": {"base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini", "api_key_env": "OPENAI_API_KEY"}}
Suggestions are never added to an estimate automatically; the adjuster accepts or rejects each one.
"""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.request
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / "config.local.json"


def config() -> dict:
    if CONFIG.exists():
        return json.loads(CONFIG.read_text()).get("vision") or {}
    return {}


def available() -> bool:
    c = config()
    return bool(c.get("base_url") and c.get("model") and os.environ.get(c.get("api_key_env", "OPENAI_API_KEY")))


def suggest(image_bytes: bytes, catalog: dict, timeout: int = 90) -> list[dict]:
    c = config()
    key = os.environ.get(c.get("api_key_env", "OPENAI_API_KEY"), "")
    if not (c.get("base_url") and c.get("model") and key):
        raise ValueError("Vision suggestions are off. See README, 'Optional vision model', to turn them on.")
    codes = "\n".join(f"{i['code']}: {i['name']} (unit {i['unit']})" for i in catalog["items"])
    prompt = ("You help an insurance adjuster. Look at the damage photo and propose line items ONLY from this list:\n"
              f"{codes}\nReturn a JSON array of objects with keys code, quantity, severity (minor|moderate|severe), "
              "note. Use [] if no listed damage is visible. Do not guess hidden damage.")
    body = {"model": c["model"], "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode()}}]}]}
    req = urllib.request.Request(c["base_url"].rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = json.loads(r.read())["choices"][0]["message"]["content"]
    return parse_suggestions(text, catalog)


def parse_suggestions(text: str, catalog: dict) -> list[dict]:
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        return []
    out = []
    for s in json.loads(m.group(0)):
        code = str(s.get("code", "")).strip().upper()
        if code not in catalog["by_code"]:
            continue
        try:
            qty = float(s.get("quantity", 0))
        except (TypeError, ValueError):
            continue
        sev = s.get("severity") if s.get("severity") in ("minor", "moderate", "severe") else "moderate"
        if qty > 0:
            out.append({"code": code, "quantity": qty, "severity": sev, "note": str(s.get("note", ""))[:200],
                        "source": "vision-suggestion"})
    return out
