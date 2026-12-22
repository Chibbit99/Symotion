# Symotion

Symotion lets AI agents build **HTML-based videos** inside a GitHub repository and render them with **GitHub Actions**. The agent writes a static web page in `video/`, GitHub's runners open that page in headless Chromium, and the results come back to the repo as MP4 recordings and PNG screenshots.

Nothing needs to be installed locally. Everything runs on GitHub Actions.

## How it works

1. An agent edits `video/index.html` (plus any CSS, JavaScript, and assets it needs in the same folder). There is no build step.
2. A workflow starts a local web server for `video/` on the runner and opens `index.html` in Chromium with Playwright.
3. The workflow either records the tab to an MP4 (**Compile video**) or saves screenshots at chosen moments (**Screenshot video**).
4. The output is committed back to the branch the workflow ran on, and also uploaded as a workflow artifact.

## Quickstart

1. Clone this repo, or create a branch from `main` for your video.
2. Tell your agent to read [`AGENT.md`](AGENT.md). It has the rules for the video and how to use each tool.
3. Ask the agent to make your video. It will build the page in `video/`, check it with screenshots, and then run the workflows you need.

To run a workflow yourself, open the **Actions** tab, pick the workflow, choose the branch, and fill in the inputs. You can also use the GitHub CLI:

```sh
gh workflow run compile-video.yml --ref <branch> -f duration=10
gh workflow run screenshot-video.yml --ref <branch> -f timestamps="1,3.5,10"
```

## Tools

| Workflow | What it does | Output |
| --- | --- | --- |
| **Compile video** (`compile-video.yml`) | Records the video page for a set number of seconds (1–600) and converts it to MP4. | `compilations/` |
| **Screenshot video** (`screenshot-video.yml`) | Takes PNG screenshots at the given seconds after load. One value or a list, up to 20. | `screenshots/` |
| **Fetch images** (`fetch-images.yml`) | Searches Wikimedia Commons for openly licensed images and downloads them with an `attribution.json` file. | `fetched-images/` |
| **Fetch MediaWiki images** (`fetch-mediawiki-images.yml`) | Searches any MediaWiki site (for example `https://minecraft.wiki/`) for images and downloads them. | `fetched-images/` |
| **Clear outputs** (`clear-outputs.yml`) | Deletes any combination of `fetched-images/`, `screenshots/`, and `compilations/`. | — |

Each workflow's inputs and limits are listed in [`AGENT.md`](AGENT.md).

## Repository layout

```
video/                  the HTML video (entry point: video/index.html)
compilations/           MP4 recordings from Compile video
screenshots/            PNG screenshots from Screenshot video
fetched-images/         images downloaded by the fetch tools
scripts/                Python helpers used by the workflows
.github/workflows/      the GitHub Actions workflows
AGENT.md                instructions for AI agents
```

## Notes

- **Verifying videos:** Agents usually can't watch MP4 files, so check the video with **Screenshot video** and look at the PNGs.
- **Fetched images are not automatically cleared for use.** Images from Wikimedia Commons carry the license listed in their `attribution.json`. Images from other wikis such as minecraft.wiki are usually copyrighted. Check the license before using them in a video.
- **Outputs are committed to the branch**, so large renders add to repository size. Use **Clear outputs** to remove old files.
