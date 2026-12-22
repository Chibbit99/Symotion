#!/usr/bin/env python3
"""Open a page in headless Chromium, record the tab for N seconds, save an MP4.

Playwright records the tab as WebM; ffmpeg converts it to H.264 MP4.
"""
import argparse
import os
import subprocess
import sys
import tempfile

from playwright.sync_api import sync_playwright

WIDTH, HEIGHT = 1280, 720


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--duration", type=float, required=True, help="seconds to record")
    parser.add_argument("--out", required=True, help="output .mp4 path")
    args = parser.parse_args()

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            context = browser.new_context(
                viewport={"width": WIDTH, "height": HEIGHT},
                record_video_dir=tmp,
                record_video_size={"width": WIDTH, "height": HEIGHT},
            )
            page = context.new_page()
            page.goto(args.url, wait_until="load")
            print(f"Recording {args.url} for {args.duration}s")
            page.wait_for_timeout(args.duration * 1000)
            video = page.video
            context.close()  # finalises the WebM file
            webm_path = video.path()
            browser.close()

        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error",
                "-i", webm_path,
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                args.out,
            ],
            check=True,
        )

    print(f"Saved {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
