# Contributing to Shorts Studio

Thanks for helping make **Shorts Studio** better!

## Design Principles

1. **Zero external dependencies.** Keep `server.py` pure Python 3.9+ standard library and the frontend plain HTML/CSS/JS with no build step, so anyone can clone and run `python3 server.py` in seconds.
2. **Local-first & AI-agent friendly.** All state lives in plain JSON files under `data/`. External scripts and AI editing agents should always be able to read/write `data/library.json` or call the REST API without losing activity history.
3. **Calm, high-density UI.** Follow the Twenty-inspired design system in `public/twenty.css`: flat `#FFFFFF` / `#FAFAFA` light surfaces, `#141414` / `#171717` dark surfaces, `1px` hairlines, `4px` square-round tags, tabular numbers, and WCAG AA contrast.

## Local Development

```bash
python3 server.py --port 4769
```

Run the test suite before opening a PR:

```bash
python3 -m unittest discover -s tests -v
```

## Opening a Pull Request

- Keep PRs focused on one improvement or bug fix.
- Include Light & Dark mode screenshots for any UI change (`1440x900` and `1280x800`).
- Verify there are zero console or network errors in browser DevTools.
