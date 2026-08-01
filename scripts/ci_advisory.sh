#!/usr/bin/env bash
#
# Run a quality check in "advisory" mode: report the outcome to the GitHub job
# summary, but never fail the build.
#
# This exists because the pre-v0.2 codebase has known lint, typing and coverage
# debt (see docs/DEVELOPMENT_PLAN.md §2). Gating on it today would leave CI
# permanently red, which teaches everyone to ignore CI. Reporting it keeps the
# debt visible and countable instead.
#
# Job-level `continue-on-error` is deliberately NOT used for this: it keeps the
# workflow green but still reports the individual check as failed, so the pull
# request shows a red cross that cannot be distinguished from a real breakage.
#
# Usage:  scripts/ci_advisory.sh "<title>" <command> [args...]
#
# When a check is clean for good, delete its wrapper and call the tool directly
# so that it becomes a hard gate.

set -uo pipefail

if [ "$#" -lt 2 ]; then
    echo "usage: $0 <title> <command> [args...]" >&2
    exit 2
fi

title="$1"
shift

log="$(mktemp)"
trap 'rm -f "$log"' EXIT

"$@" >"$log" 2>&1
status=$?

cat "$log"

summary="${GITHUB_STEP_SUMMARY:-/dev/null}"
{
    echo "### ${title}"
    echo
    if [ "$status" -eq 0 ]; then
        echo ":white_check_mark: Clean — this check is ready to become blocking."
    else
        echo ":warning: **Advisory failure** (exit ${status}) — known pre-v0.2"
        echo "debt, not blocking this pull request."
        echo
        echo "<details><summary>Show output</summary>"
        echo
        echo '```'
        cat "$log"
        echo '```'
        echo
        echo "</details>"
    fi
    echo
} >>"$summary"

exit 0
