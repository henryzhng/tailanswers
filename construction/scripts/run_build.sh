#!/usr/bin/env bash
# Build domains one at a time with the current pipeline; each domain is run <prefix>-<DOMAIN>.
# Long builds run as owner-approved detached one-off jobs (v3: approved 2026-12-10), e.g.
#   cd /home/triangle/research
#   setsid nohup bash elicitation/construction/scripts/run_build.sh v3 taxonomy/taxonomy_v0.4.json PPL MED > .tmp/v3_driver.log 2>&1 < /dev/null &
# Finished domains are skipped (re-running resumes); a failed domain is retried once (LLM cache resumes it).
# Progress: data/runs/<prefix>_status.txt. Full logs: .tmp/<prefix>_logs/ (not tracked).
set -u
PREFIX=$1; TAXONOMY=$2; shift 2; DOMAINS="$*"
cd "$(dirname "$0")/.."  # elicitation/construction/
source ./env.sh
STATUS=data/runs/${PREFIX}_status.txt
LOG_DIR="$PROJECT_ROOT/.tmp/${PREFIX}_logs"
mkdir -p "$LOG_DIR"
note() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" >> "$STATUS"; }

note "driver started (pid $$): $TAXONOMY, domains $DOMAINS"
for domain in $DOMAINS; do
    run="$PREFIX-$domain"
    if [ -f "data/runs/$run/questions.jsonl" ]; then note "$run already complete, skipping"; continue; fi
    for attempt in 1 2; do
        note "$run attempt $attempt started"
        if python -W ignore scripts/run_pipeline.py --run-id "$run" --domains "$domain" --taxonomy "$TAXONOMY" >> "$LOG_DIR/$run.log" 2>&1; then
            note "$run complete: $(grep -E 'questions accepted' "$LOG_DIR/$run.log" | tail -1)"
            break
        fi
        note "$run attempt $attempt FAILED (see $LOG_DIR/$run.log)"
    done
done
note "driver finished"
