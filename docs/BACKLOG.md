# Backlog

## Report temporary and permanent feed failures differently

The code change belongs in news-radar (`feed_fetcher.py`, `html_generator.py`). Problem Feeds prints the raw exception text, and a dead feed looks the same as a feed that timed out once. Reddit's RSS returned 404 on 12 digests between 2026-11-18 and 2026-11-29 before anyone noticed.

- Show a short reason such as "timed out after 3 attempts" in place of the exception text. Retries already keep a feed that recovers off the list.
- Flag a feed as probably dead after three consecutive days of 404 or 410 responses. This needs a per-feed failure history that persists between runs.

## Done: retire the GitHub Pages deploy (2026-11-12)

The live site moved to https://keithfry.net/techradar/ on 2026-11-11. On 2026-11-12 the Pages workflow (`.github/workflows/deploy-pages.yml`) and the `PAGES_CLEANUP_DUE` reminder in `hooks/publish.py` were removed. `deploy_techradar.sh` is now the only deploy.
