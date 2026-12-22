#!/usr/bin/env python3
"""Search a MediaWiki site for images matching a query and download them.

Works with any MediaWiki site that exposes api.php (for example
https://minecraft.wiki/). Uses only the Python standard library so it runs on
a stock GitHub runner. Writes the images plus an attribution.json file into
<out>/<wiki-host>/<query-slug>/.
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

USER_AGENT = "symotion-mediawiki-fetcher/1.0 (https://github.com/Chibbit99/Symotion; GitHub Actions)"
MAX_BYTES = 15 * 1024 * 1024  # skip anything larger than 15 MB
THUMB_WIDTH = 1600  # ask the wiki for a resized copy to keep downloads small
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


def resolve_api(wiki_url):
    """Accept a wiki root (https://minecraft.wiki/), a path (https://host/w/),
    or a direct api.php URL, and return (api_url, article_base)."""
    parsed = urllib.parse.urlparse(wiki_url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"wiki URL must be http(s) with a host: {wiki_url!r}")
    path = parsed.path.rstrip("/")
    if path.endswith("/api.php"):
        base_path = path[: -len("/api.php")]
    else:
        base_path = path
    root = f"{parsed.scheme}://{parsed.netloc}{base_path}"
    return f"{root}/api.php", root


def search(api_url, query, count):
    """Return File: pages matching the query, in relevance order."""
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
    data, _ = http_get(f"{api_url}?{params}")
    payload = json.loads(data)
    if "error" in payload:
        raise RuntimeError(f"MediaWiki API error: {payload['error'].get('info', payload['error'])}")
    pages = payload.get("query", {}).get("pages", [])
    pages.sort(key=lambda p: p.get("index", 0))
    return pages


def meta_value(extmeta, key):
    value = (extmeta.get(key) or {}).get("value", "")
    # Artist and description fields contain HTML; strip tags for plain text.
    return html.unescape(re.sub(r"<[^>]+>", "", value)).strip() or None


def slugify(text):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug or "query"


def original_filename(title, ctype, url):
    """Keep the wiki's own file name (e.g. 'MCD2 Blub Render.png').

    Only characters that are unsafe in file paths are replaced. If the wiki
    serves a different format than the original (for example an SVG rendered
    as PNG), the served extension is appended so the file opens correctly.
    """
    name = title.removeprefix("File:").strip() or "image"
    name = re.sub(r'[/\\:*?"<>|\x00-\x1f]', "_", name).strip(" .") or "image"
    served_ext = EXT_BY_TYPE.get(ctype) or os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".jpg"
    original_ext = os.path.splitext(name)[1].lower()
    if original_ext != served_ext:
        name += served_ext
    return name


def unique_name(out_dir, name):
    """Add _2, _3, ... before the extension if the name is already taken."""
    stem, ext = os.path.splitext(name)
    candidate, n = name, 2
    while os.path.exists(os.path.join(out_dir, candidate)):
        candidate = f"{stem}_{n}{ext}"
        n += 1
    return candidate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--wiki-url", required=True, help="wiki root or api.php URL")
    parser.add_argument("--query", required=True)
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--out", required=True, help="base output directory")
    args = parser.parse_args()

    api_url, article_base = resolve_api(args.wiki_url)
    host_slug = slugify(urllib.parse.urlparse(api_url).netloc)
    out_dir = os.path.join(args.out, host_slug, slugify(args.query))
    os.makedirs(out_dir, exist_ok=True)
    print(f"Searching {api_url} for {args.query!r}")

    pages = search(api_url, args.query, args.count)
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
        title = page.get("title", "")  # e.g. "File:Example.png"
        filename = unique_name(out_dir, original_filename(title, ctype, url))
        with open(os.path.join(out_dir, filename), "wb") as fh:
            fh.write(data)

        extmeta = info.get("extmetadata") or {}
        saved.append({
            "file": filename,
            "source_url": url,
            "page": article_base + "/wiki/" + urllib.parse.quote(title.replace(" ", "_")),
            "title": title.removeprefix("File:"),
            "description": meta_value(extmeta, "ImageDescription"),
            "creator": meta_value(extmeta, "Artist"),
            "license": meta_value(extmeta, "LicenseShortName"),
            "license_url": meta_value(extmeta, "LicenseUrl"),
        })
        print(f"saved {filename} <- {title}")

    with open(os.path.join(out_dir, "attribution.json"), "w", encoding="utf-8") as fh:
        json.dump({"query": args.query, "source": api_url, "images": saved},
                  fh, indent=2, ensure_ascii=False)

    print(f"Saved {len(saved)} image(s) to {out_dir}")
    return 0 if saved else 1


if __name__ == "__main__":
    sys.exit(main())
