#!/usr/bin/env python3
"""Search Wikimedia Commons for images matching a query and download them.

Uses only the Python standard library so it runs on a stock GitHub runner.
Writes the images plus an attribution.json file into the output directory.
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

API_URL = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "symotion-image-fetcher/1.0 (https://github.com/Chibbit99/Symotion; GitHub Actions)"
MAX_BYTES = 15 * 1024 * 1024  # skip anything larger than 15 MB
THUMB_WIDTH = 1600  # ask Commons for a resized copy to keep downloads small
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
    """Return Commons file pages matching the query, in relevance order."""
    params = urllib.parse.urlencode({
        "action": "query",
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,  # File: namespace
        "gsrlimit": min(max(count * 3, 10), 50),
        "prop": "imageinfo",
        "iiprop": "url|mime|size|extmetadata",
        "iiurlwidth": THUMB_WIDTH,
        "format": "json",
        "formatversion": 2,
    })
    data, _ = http_get(f"{API_URL}?{params}")
    pages = json.loads(data).get("query", {}).get("pages", [])
    pages.sort(key=lambda p: p.get("index", 0))
    return pages


def meta_value(extmeta, key):
    value = (extmeta.get(key) or {}).get("value", "")
    # Artist and description fields contain HTML; strip tags for plain text.
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip() or None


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

    pages = search(args.query, args.count)
    if not pages:
        print(f"No results for {args.query!r}", file=sys.stderr)
        return 1

    saved = []
    for page in pages:
        if len(saved) >= args.count:
            break
        info = (page.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url")
        if not url or not info.get("mime", "").startswith("image/"):
            continue
        try:
            data, ctype = http_get(url)
        except Exception as exc:  # network errors, 404s, timeouts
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

        extmeta = info.get("extmetadata") or {}
        title = page.get("title", "")  # e.g. "File:Example.jpg"
        saved.append({
            "file": filename,
            "source_url": url,
            "page": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "title": title.removeprefix("File:"),
            "description": meta_value(extmeta, "ImageDescription"),
            "creator": meta_value(extmeta, "Artist"),
            "license": meta_value(extmeta, "LicenseShortName"),
            "license_url": meta_value(extmeta, "LicenseUrl"),
        })
        print(f"saved {filename} <- {title}")

    with open(os.path.join(out_dir, "attribution.json"), "w", encoding="utf-8") as fh:
        json.dump({"query": args.query, "source": "Wikimedia Commons", "images": saved},
                  fh, indent=2, ensure_ascii=False)

    print(f"Saved {len(saved)} image(s) to {out_dir}")
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
