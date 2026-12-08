# HoopDeck Scheduler

A personal Buffer replacement for HoopDeck. Schedule Instagram posts (Reels, photos, carousels) and TikTok drafts from a simple web page. GitHub Actions publishes them. Free to run.

- Page: https://lygsie.github.io/hoopdeck-scheduler/
- First-time setup: [SETUP.md](SETUP.md)
- Status: GitHub Pages must be on (Settings > Pages > main /docs)

| Part | File |
|---|---|
| Web page | `docs/index.html` |
| Publisher | `scripts/publish.py` (Python, standard library only) |
| Every-15-minute run | `.github/workflows/publish.yml` |
| Weekly token renewal | `.github/workflows/weekly.yml` |
| Queue | `data/posts.json` |
| Connection status | `data/status.json` |
