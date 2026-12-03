# Lyceum — microlearning prototype (AIXCEEDS)

Five minutes a day with the minds that built business: the Valley, the Ancients and, since November 2026, the Masters of attitude, selling and persuasion. Single-file web app + a curator agent that adds cards on a schedule (default 4 Valley + 3 Ancients + 3 Masters per run).

## Install on a phone
Open https://hernangabrieli.github.io/Lyceum/ in Safari or Chrome and choose "Add to Home Screen": it installs as an app (icon, full screen, offline after the first visit). Progress is stored per browser, so the installed app starts with a fresh streak.

## Quick start
```bash
python3 -m unittest discover -s tests   # the corpus rules and the three scripts
node --test tests/*.test.js             # the reader's progress (streak, goal, review)
python3 scripts/build.py          # -> dist/index.html
open dist/index.html              # or double-click; nothing to install
```

## Serve it (Docker, e.g. on the Tailscale PC)
```bash
docker compose up -d              # nginx on http://localhost:8087 serving ./dist read-only
```
Rebuilding `dist/` is enough; nginx serves the new file immediately.

## Run the curator by hand (Claude Code, from the repo root)
```bash
claude "Run the lyceum-curator skill: one batch of 10 cards with the default split. Verify every source. End with the report."
```

## Run it every 12 hours (headless)
- Windows (this PC): `ops/run_curator.ps1` + the `schtasks` line in `ops/README.md`.
- Linux/macOS: `ops/run_curator.sh` + the cron line in `ops/README.md`.
- GitHub Actions (optional, uses an API key, not the subscription): `.github/workflows/curate.yml`.

## GitHub
```bash
# from the repo root on the PC, after creating an empty private repo on github.com (no README, no .gitignore)
git remote add origin https://github.com/HernanGabrieli/Lyceum.git
git push -u origin main
# or, with the GitHub CLI:  gh repo create HernanGabrieli/Lyceum --private --source=. --remote=origin --push
```
Then in the repository settings: Pages → Build and deployment → Source: **GitHub Actions**. Every push to `main` that touches `content/`, `site/` or `scripts/` rebuilds `dist/` and deploys it to `https://hernangabrieli.github.io/Lyceum/`. `dist/` is not committed; it is built by the workflow (and locally by `scripts/build.py` for Docker or for publishing to claude.ai).

Cloud curator (optional): add the repository secret `ANTHROPIC_API_KEY`; `.github/workflows/curate.yml` then runs the curator on its cron, pushes the commit and calls `pages.yml` to test, build and redeploy. A run that produces no commit is marked failed. GitHub starts scheduled runs late, sometimes by many hours: a missing batch in the morning is usually a late run, and the Actions tab tells which. It bills the API, not the Claude subscription.

## Publish to claude.ai
Run `python3 scripts/build.py` first. `dist/index.html` is self-contained: in a chat with the Artifact tool, publish it with `url` of the existing artifact. The artifact's own database (`cards` collection) is no longer used; this repo is the source of truth.
