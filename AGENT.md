# AGENT.md

Instructions for AI agents working in this repo. Symotion lets you create an HTML-based video and produce MP4 recordings and PNG screenshots of it using GitHub Actions.

## Hard rules for the video

1. **Keep all video files in `/video`.** The HTML, CSS, JavaScript, images, fonts, and audio for the video live in the `video/` folder. Do not put video assets anywhere else in the repo.
2. **The entry point is `video/index.html`.** The workflows serve `video/` on `http://localhost:8000` and open `index.html`.
3. **Static only, no build step.** Write plain HTML, CSS, and JavaScript that a browser can run directly. Do not use npm, bundlers, transpilers, TypeScript, JSX, or frameworks that need compiling. Do not add `package.json`, `vite.config`, or similar files for the video.
4. **Use relative paths** for every asset (`./assets/clip.png`, `styles.css`), never absolute paths or `localhost` URLs.
5. **Keep it self-contained.** Prefer local files over remote CDNs, so the recording doesn't depend on network speed or outside services.
6. **Run in real time.** Recordings and screenshots are captured in real time, so animate with CSS animations, `requestAnimationFrame`, or timers driven by elapsed time. Do not assume frames advance faster or slower than wall-clock time.

## Making a video

1. Create or edit files in `video/`. Start from `video/index.html` and add more files there as needed.
2. Open `video/index.html` in a browser to check it works. You can serve the folder with `python3 -m http.server 8000 --directory video` and visit `http://localhost:8000/`.
3. Decide how long the video runs and when key moments happen. Screenshot timestamps count seconds after the page finishes loading.
4. Commit your changes, then run the workflows below on the branch you're working on.

## Verifying the video

You most likely **cannot view video files** (MP4 recordings). Do not rely on **Compile video** to check your work. Verify with screenshots instead:

1. Run **Screenshot video** with timestamps that cover the key moments, for example `0.5,2,4,6`.
2. Open the PNG files in `screenshots/` with your image viewer (`read_file` or similar).
3. Check the layout, text, colours, and state at each timestamp. If something is wrong, fix `video/` and screenshot again.

Use **Compile video** only when the user wants the MP4 itself. Its output is for the user to watch.

## GitHub Actions tools

All tools are manual (`workflow_dispatch`). Run them from the **Actions** tab, or from the CLI with `gh workflow run <file> -f <input>=<value> --ref <branch>`. Each tool that writes output commits it back to the branch it ran on.

### Compile video (`compile-video.yml`)
Records the `video/` page in headless Chromium and saves an MP4.
- `duration` (required): seconds to record, from 1 to 600. Default `10`.
- `name` (optional): file name without extension, using letters, numbers, `.`, `-`, `_`.
- Output: `compilations/<UTC timestamp>_<name>.mp4`, 1280×720.

### Screenshot video (`screenshot-video.yml`)
Captures PNG screenshots of the page at chosen times.
- `timestamps` (required): comma-separated seconds after load, for example `5` for one screenshot or `1,3.5,10` for several. Up to 20 values, each up to 600.
- Output: `screenshots/<UTC timestamp>_<seconds>s.png`, 1280×720.

### Fetch images (`fetch-images.yml`)
Searches Wikimedia Commons for openly licensed images.
- `query` (required): search terms.
- `count` (optional): 1 to 20. Default `5`.
- Output: `fetched-images/<query>/` with an `attribution.json` file that lists each image's title, creator, and license.

### Fetch MediaWiki images (`fetch-mediawiki-images.yml`)
Searches any MediaWiki site (for example `https://minecraft.wiki/`) for images.
- `wiki_url` (required): the wiki's root URL. Default `https://minecraft.wiki/`.
- `query` (required): search terms.
- `count` (optional): 1 to 20. Default `5`.
- Output: `fetched-images/<wiki-host>/<query>/`, with original file names and an `attribution.json`.
- Images from non-open wikis are usually copyrighted. Check the license before reusing them in a video.

### Clear fetched images (`clear-fetched-images.yml`)
Deletes the selected output folders and commits the change. Only run it when the user asks.
- `clear_fetched_images` (checkbox): delete `fetched-images/`. Default on.
- `clear_screenshots` (checkbox): delete `screenshots/`. Default off.
- `clear_compilations` (checkbox): delete `compilations/`. Default off.

## Workflow

1. Build the video in `video/` following the rules above.
2. Fetch any images you need with the fetch tools, then reference them from `video/` (copy or move them into `video/` first, since the video can only use files under `video/`).
3. Verify with **Screenshot video** and view the PNGs (see "Verifying the video"). Run **Compile video** only when the user wants the MP4.
4. Read the run logs (`gh run view <id> --log`) if a run fails, fix the cause, and run it again.
