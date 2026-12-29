# Backlog

## P1: "More" on read-along stories

Bring the Android podcast app's More feature to the digest pages. While following a story in Read along, the reader taps More and hears a longer take on it, with its own highlighted text. The episode then resumes where it stopped.

- The app (`../podcast-app`, `deepdive/DeepDiveOrchestrator.kt`) generates on tap: it fetches the article, writes a script that goes beyond the summary, and voices it. The site is static, so generating on tap would need a server or a public endpoint that spends an API key.
- Suggested approach: generate the extra audio and transcript in the morning run. news-radar already has the article text (`_article_text`, dropped before the JSON is written), the local model, Kokoro and sentence timings. The page script is `_READ_ALONG_JS` in `html_generator.py`, and the styles are in `techradar/radar.css`.
- Cost: more run time and storage. The AI episode for 2026-12-28 had 27 stories averaging 112 words, so a longer take on each could more than double the daily audio. The MP3s are committed to git.
- Retention (`newsradar/retention.py`) must also delete the new files after 90 days.
- Still to decide: what the longer take covers, how long it runs, and whether every story gets one.

## Report temporary and permanent feed failures differently

The code change belongs in news-radar (`feed_fetcher.py`, `html_generator.py`). Problem Feeds prints the raw exception text, and a dead feed looks the same as a feed that timed out once. Reddit's RSS returned 404 on 12 digests between 2026-11-18 and 2026-11-29 before anyone noticed.

- Show a short reason such as "timed out after 3 attempts" in place of the exception text. Retries already keep a feed that recovers off the list.
- Flag a feed as probably dead after three consecutive days of 404 or 410 responses. This needs a per-feed failure history that persists between runs.

## Done: retire the GitHub Pages deploy (2026-11-12)

The live site moved to https://keithfry.net/techradar/ on 2026-11-11. On 2026-11-12 the Pages workflow (`.github/workflows/deploy-pages.yml`) and the `PAGES_CLEANUP_DUE` reminder in `hooks/publish.py` were removed. `deploy_techradar.sh` is now the only deploy.
