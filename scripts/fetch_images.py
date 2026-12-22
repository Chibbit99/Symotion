#!/usr/bin/env python3
"""Search Openverse for images matching a query and download them.

Uses only the Python standard library so it runs on a stock GitHub runner.
Writes the images plus an attribution.json file into the output directory.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API_URL = "https://api.openverse.org/v1/images/"
USER_AGENT = "symotion-image-fetcher/1.0 (GitHub Actions)"
MAX_BYTES = 15 * 1024 * 1024  # skip anything larger than 15 MB
EXT_BY_TYPE = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
}


def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(MAX_BYTES + 1), resp.headers.get("Content-Type", "")


def search(query, count):
    params = urllib.parse.urlencode({"q": query, "page_size": min(max(count * 3, 10), 50)})
    data, _ = http_get(f"{API_URL}?{params}")
    return json.loads(data).get("results", [])


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "query"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--out", required=True, help="base output directory")
    args = parser.parse_args()

    out_dir = os.path.join(args.out, slugify(args.query))
    os.makedirs(out_dir, exist_ok=True)

    results = search(args.query, args.count)
    if not results:
        print(f"No results for {args.query!r}", file=sys.stderr)
        return 1

    saved = []
    for item in results:
        if len(saved) >= args.count:
            break
        url = item.get("url")
        if not url:
            continue
        try:
            data, ctype = http_get(url)
        except Exception as exc:  # hotlink blocks, 404s, timeouts
            print(f"skip {url}: {exc}", file=sys.stderr)
            continue
        if len(data) > MAX_BYTES:
            print(f"skip {url}: too large", file=sys.stderr)
            continue
        ctype = ctype.split(";")[0].strip().lower()
        ext = EXT_BY_TYPE.get(ctype) or os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".jpg"
        filename = f"{len(saved) + 1:02d}{ext}"
        with open(os.path.join(out_dir, filename), "wb") as fh:
            fh.write(data)
        saved.append({
            "file": filename,
            "source_url": url,
            "page": item.get("foreign_landing_url"),
            "title": item.get("title"),
            "creator": item.get("creator"),
            "license": item.get("license"),
            "license_url": item.get("license_url"),
        })
        print(f"saved {filename} <- {url}")

    with open(os.path.join(out_dir, "attribution.json"), "w", encoding="utf-8") as fh:
        json.dump({"query": args.query, "images": saved}, fh, indent=2, ensure_ascii=False)

    print(f"Saved {len(saved)} image(s) to {out_dir}")
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
