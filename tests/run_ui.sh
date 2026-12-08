#!/bin/sh
# Run a UI test script inside Presentations on an X display (Xvfb): run_ui.sh script.py [file]
HERE="$(cd "$(dirname "$0")" && pwd)"
export BPSS_TEST_SCRIPT="$HERE/$1" BPSS_SLIDES_SHARE="${BPSS_SLIDES_SHARE:-$HERE/../share}"
export XDG_CONFIG_HOME="$(mktemp -d)" XDG_DATA_HOME="$(mktemp -d)" BPSS_TEST_DELAY=1500 UI_OUT="${UI_OUT:-/tmp/ui_out}"
cd "$HERE/../app"
if [ -n "$2" ]; then exec timeout ${UI_TIMEOUT:-180} python3 -m bpss_slides "$2"; fi
exec timeout ${UI_TIMEOUT:-180} python3 -m bpss_slides
