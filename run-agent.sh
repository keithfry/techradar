#!/bin/bash
# launchd wrapper: launchd plist paths can't use strftime, so stamp the
# log filename here, then run the scan and the tuner.
set -euo pipefail

# launchd starts jobs with a minimal PATH (/usr/bin:/bin:/usr/sbin:/sbin).
# The tuner runs the ollama command, which lives in /usr/local/bin.
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"

# Keep the Mac awake until this script exits, tuner included. -i blocks idle
# sleep on battery or power. -s also blocks other sleep, on power only: with
# the lid closed on battery, the Mac still sleeps and the run stalls.
caffeinate -i -s -w $$ &

cd /Users/keithfry/projects/techradar
mkdir -p logs

LOG_DATE="$(date +%Y-%m-%d)"
for i in "$@"; do
    case "$i" in
        --date=*) LOG_DATE="${i#--date=}" ;;
        --date) LOG_DATE_NEXT=1 ;;
        *) if [ "${LOG_DATE_NEXT:-0}" = 1 ]; then LOG_DATE="$i"; LOG_DATE_NEXT=0; fi ;;
    esac
done

LOG_FILE="logs/techradar-agent-${LOG_DATE}.log"

# Run the scan, keep its exit status, and never let set -e stop the script here.
status=0
/opt/homebrew/bin/uv run run.py --config config/config.toml --time 08:00 "$@" >>"$LOG_FILE" 2>&1 || status=$?

# launchd ignores the exit status, so show a failed run on screen.
if [ "$status" != 0 ]; then
    echo "run failed (exit $status)" >>"$LOG_FILE"
    osascript -e "display notification \"See $LOG_FILE\" with title \"Tech Radar run failed\"" >>"$LOG_FILE" 2>&1 || true
fi

# Tune only after a Friday scan, from the 7 days of evidence ending that day.
# Evidence stays for 30 days. A run that finishes saves the judge's verdicts, so
# later runs skip those records and test each change on them too. A failed or
# stopped run saves none. The weekday comes from LOG_DATE, so a --date backfill for a Friday
# tunes too. Other days log a skip line and exit with the scan's status. After
# a failed Friday, tune the missed week by hand with --days 14.
if [ "$(date -j -f %Y-%m-%d "$LOG_DATE" +%u)" != 5 ]; then
    echo "tuner skipped (runs on Fridays)" >>"$LOG_FILE"
    exit "$status"
fi

# Tune after the scan, even when it failed: the tuner judges whatever evidence
# was recorded. A tuner failure is logged and never changes the exit status.
# perl's alarm stops the tuner after TUNE_TIMEOUT seconds (macOS has no
# timeout command). A stopped run exits 142. Applying takes seconds at the
# end of a run, so a stop almost always lands before it; the report path in
# the log says how far the run got. A daily tune took 13 to 20 minutes, so a
# week's evidence gets 4 hours.
TUNE_TIMEOUT=14400
tune_status=0
PYTHONUNBUFFERED=1 perl -e 'alarm shift; exec @ARGV' "$TUNE_TIMEOUT" \
    /opt/homebrew/bin/uv run run.py tune --config config/config.toml --date "$LOG_DATE" --days 7 >>"$LOG_FILE" 2>&1 || tune_status=$?
if [ "$tune_status" = 142 ]; then
    echo "tuner failed (stopped after ${TUNE_TIMEOUT}s)" >>"$LOG_FILE"
elif [ "$tune_status" != 0 ]; then
    echo "tuner failed (exit $tune_status)" >>"$LOG_FILE"
fi

exit "$status"
