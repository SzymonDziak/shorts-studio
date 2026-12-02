<div align="center">

<img src="docs/logo.svg" alt="Shorts Studio" width="60" height="60" />

# Shorts Studio

**A local-first short-form video studio, one-take teleprompter, and AI activity tracker.**  
Built for creators, founders, and automated AI video editing pipelines — with **zero external dependencies**.

[![CI](https://github.com/SzymonDziak/shorts-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/SzymonDziak/shorts-studio/actions/workflows/ci.yml)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-0B5C7A?style=flat)
![Zero Dependencies](https://img.shields.io/badge/dependencies-zero-308052?style=flat)
![License: MIT](https://img.shields.io/badge/license-MIT-52525B?style=flat)

<br />

<img src="docs/screenshots/library-light.png" alt="Shorts Studio Library View (Light Mode)" width="100%" />

</div>

---

## Why Shorts Studio?

Cloud content calendars break down the moment you film 500 MB raw `.mov` files or wire up local AI video editors (FFmpeg, Remotion, HyperFrames, Claude Code, custom scripts):

- **Local-first & instant.** Everything lives in plain JSON (`data/library.json` + `data/activity.json`). Preview raw takes and edited cuts directly from disk via HTTP range streaming — no uploading gigabytes just to review a clip.
- **Built for AI video pipelines.** When an AI editor drops a new render into `data/library.json` (or calls the REST API), Shorts Studio automatically diffs disk changes, logs an `AI updated edited video` event with an exact timestamp, and bumps the master `Last Updated` field.
- **Zero dependencies, zero build step.** Pure Python 3.9+ standard library backend + vanilla HTML/CSS/JS frontend with bundled open-source fonts (`Inter`, `Space Grotesk`, `JetBrains Mono`). Clone and run in five seconds.
- **Calm, high-density UI.** Twenty-inspired flat workspace with Light & Dark modes, `1px` hairlines, tabular timestamps, drag-to-resize columns (with double-click auto-fit & saved widths), multi-status filtering, and a full-screen eye-line teleprompter.

---

## Quickstart

```bash
git clone https://github.com/SzymonDziak/shorts-studio.git
cd shorts-studio
python3 server.py
```

Open **[http://127.0.0.1:4769](http://127.0.0.1:4769)** in your browser.

> On first launch, Shorts Studio automatically seeds `data/library.json` with 10 sample short-form scripts and backfilled activity timelines so you can explore every view immediately. Pass `--no-seed` to start from an empty library.

---

## Feature Tour

### Dark Mode, Record Detail Drawer & Per-Script Activity Log
Inspect spoken beats, inline production notes, raw/edited video playback, publishing checklists, and a complete timestamped activity history — including a clickable 6-milestone timestamp grid (`To Record`, `Recorded`, `AI Edit`, `Editing`, `Ready`, `Posted`) that sorts your entire library by any milestone date.

<img src="docs/screenshots/library-dark.png" alt="Shorts Studio Dark Mode with Record Detail Drawer and Activity Timeline" width="100%" />

### Global Activity Log & Multi-Status Filtering
Switch to **Activity** to see every event across all scripts chronologically (`Added as To Record`, every status change, raw take attach/upload, AI edited video updates, and platform toggles). Filter by event type, single or multiple statuses (`Shift+Click` on the rail/KPIs or `+ Filter → Status (multi)`), recency (`Last 24h`, `Last 3 days`, `Last 7 days`), or search query.

<img src="docs/screenshots/activity-log.png" alt="Shorts Studio Global Activity Log" width="100%" />

### One-Take Teleprompter
Press **`T`** from anywhere to launch a distraction-free teleprompter with an adjustable **Eye-Line reading band**, visual separation between spoken words and `STAGE CUE · DO NOT READ` directions, key-phrase highlighting, glass-rig **Mirror** mode, Light/Dark paper toggle, and one-key **Mark Recorded & Next (`R`)** / **Attach Latest Take & Next (`A`)**.

<img src="docs/screenshots/teleprompter.png" alt="Shorts Studio One-Take Teleprompter" width="100%" />

### House Style Board
Rotate three cohesive 9:16 visual themes (`Onyx`, `Linen`, `Pearl`) across your publishing schedule and persist your default style to `data/style-picks.json` for your rendering scripts to read.

<img src="docs/screenshots/styles-light.png" alt="Shorts Studio House Styles" width="100%" />

---

## Connecting Your AI Video Editor or Scripts

Shorts Studio supports **two** effortless ways for external scripts or AI agents to sync edited videos and status changes:

### Option 1: Call the Local REST API

| Method & Endpoint | Purpose |
|---|---|
| `GET /api/library` | Full script library enriched with `last_updated_at`, `status_timestamps`, `latest_edit_at`, and `activity_log` |
| `GET /api/activity` | Global activity feed (`?type=edited_updated&status=ready_to_post&dir=desc&limit=500`) |
| `POST /api/scripts` | Create a new script (automatically logs `Added as To Record` / `Draft`) |
| `PATCH /api/scripts/:id` | Update status, style, spoken beats, notes, or platform toggles |
| `POST /api/scripts/:id/attach-raw` | Attach a local raw `.mov`/`.mp4` take, mark `Recorded`, and append to `data/edit-queue.jsonl` |
| `POST /api/scripts/:id/upload-raw` | Upload raw video bytes directly from browser drag-and-drop |
| `POST /api/scripts/:id/attach-edited` | Link an AI-rendered cut, log `AI updated edited video`, and move status to `Ready` |

```bash
# Example: AI agent finishes rendering a Short and registers the new cut
curl -X POST http://127.0.0.1:4769/api/scripts/s05-batch-ten-scripts/attach-edited \
  -H "Content-Type: application/json" \
  -d '{
    "path": "./renders/s05-batch-ten-linen.mp4",
    "style": "linen",
    "duration_s": 34,
    "gate_status": "PASS · -14 LUFS",
    "status": "ready_to_post",
    "actor": "ai"
  }'
```

### Option 2: Write Directly to `data/library.json` (Sidecar Auto-Sync)
If your AI agent or batch script edits `data/library.json` directly on disk (for example, prepending a new entry to `edited_videos` and flipping `status` to `"ready_to_post"`), Shorts Studio detects the diff against `data/activity.json` on the very next read or mutation — automatically logging the AI update, preserving its exact timestamp, and updating `last_updated_at` with zero write conflicts.

---

## Keyboard Shortcuts

| Context | Shortcut | Action |
|---|---|---|
| Library | `/` | Focus search bar |
| Library | `T` | Launch One-Take Teleprompter |
| Library | `[` | Toggle left sidebar rail |
| Library | `Shift + Click` | Multi-select statuses in rail or topbar KPIs |
| Library | `Cmd/Ctrl + A` | Select all visible scripts for bulk status/style update |
| Library | `Esc` | Close menu, clear selection, or close detail drawer |
| Teleprompter | `↑` / `↓` / `Space` | Scroll smoothly by line / page |
| Teleprompter | `←` / `→` | Previous / Next script |
| Teleprompter | `+` / `-` | Scale font size (65% – 240%) |
| Teleprompter | `G` / `M` | Toggle Eye-Line guide / Mirror for glass rig |
| Teleprompter | `R` | Mark `Recorded` and advance to next script |
| Teleprompter | `A` | Attach latest unattached recording and advance |

---

## Configuration

All paths and ports can be customized via CLI flags or environment variables:

| CLI Flag | Environment Variable | Default | Description |
|---|---|---|---|
| `--host` | `SHORTS_STUDIO_HOST` | `127.0.0.1` | Interface to bind |
| `--port` | `SHORTS_STUDIO_PORT` | `4769` | Local HTTP port |
| `--data-dir` | `SHORTS_STUDIO_DATA_DIR` | `./data` | Stores `library.json`, `activity.json`, `uploads/` |
| `--recordings-dir` | `SHORTS_STUDIO_RECORDINGS_DIR` | `~/Movies/Recordings` or `./recordings` | Watched folder for raw `.mov`/`.mp4` takes |
| `--renders-dir` | `SHORTS_STUDIO_RENDERS_DIR` | `./renders` | Allowed local folder for edited renders |
| `--no-seed` | — | `false` | Skip auto-seeding demo scripts on first run |

```bash
# Example: watch your OBS / QuickTime recordings folder on a custom port
python3 server.py --port 4800 --recordings-dir ~/Movies/YouTube\ Recordings
```

---

## Project Structure

```text
shorts-studio/
├── server.py               # Thread-safe, zero-dependency HTTP server + activity engine
├── seed.py                 # First-run demo script library seeder
├── public/
│   ├── index.html          # Script Library, Global Activity Log, Detail Drawer & Teleprompter
│   ├── styles.html         # Interactive House Style Board (Onyx / Linen / Pearl)
│   ├── twenty.css          # Shared Light & Dark Twenty-inspired design tokens
│   └── fonts/              # Bundled SIL OFL fonts (Inter, Space Grotesk, JetBrains Mono)
├── tests/
│   └── test_server.py      # Concurrency, backfill, external-sync, and timezone unit tests
└── docs/
    ├── logo.svg
    └── screenshots/
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT © 2026 [Szymon Dziak](https://github.com/SzymonDziak)
