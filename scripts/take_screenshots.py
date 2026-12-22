#!/usr/bin/env python3
"""Open a page in headless Chromium and save screenshots at given timestamps.

Timestamps are seconds after the page finishes loading, e.g. "2" or "1,3.5,10".
"""
import argparse
import datetime
import os
import sys
import time

from playwright.sync_api import sync_playwright

WIDTH, HEIGHT = 1280, 720


def parse_timestamps(text):
    values = sorted({float(part) for part in text.split(",") if part.strip()})
    if not values or any(v < 0 for v in values):
        raise ValueError("timestamps must be non-negative numbers, comma separated")
    return values


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--timestamps", required=True, help="comma-separated seconds")
    parser.add_argument("--out", required=True, help="output directory")
    args = parser.parse_args()

    times = parse_timestamps(args.timestamps)
    os.makedirs(args.out, exist_ok=True)
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d-%H%M%S")

    saved = []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.goto(args.url, wait_until="load")
        start = time.monotonic()
        for t in times:
            wait = t - (time.monotonic() - start)
            if wait > 0:
                page.wait_for_timeout(wait * 1000)
            path = os.path.join(args.out, f"{stamp}_{t:g}s.png")
            page.screenshot(path=path)
            saved.append(path)
            print(f"saved {path} at {time.monotonic() - start:.2f}s")
        browser.close()

    print(f"Saved {len(saved)} screenshot(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
