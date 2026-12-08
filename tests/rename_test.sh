#!/bin/sh
# The BPSS rename (0.14): Presentations under its new name, settings and recovery copies carried
# over from the old folders, and file-type defaults moved to the new desktop id.
#   rename_test.sh            the source tree        rename_test.sh installed   the installed package
HERE="$(cd "$(dirname "$0")" && pwd)"
rc=0
T="$(mktemp -d)"
OLD=folio-show
mkdir -p "$T/config/$OLD" "$T/data/$OLD/recovery" "$T/data/applications"
echo '{"recent": [], "author": "Rena Testa"}' > "$T/config/$OLD/settings.json"
echo x > "$T/data/$OLD/recovery/keep.txt"
printf '[Default Applications]\napplication/vnd.openxmlformats-officedocument.presentationml.presentation=org.%s.Show.desktop\n' folio \
  > "$T/data/applications/mimeapps.list"
export XDG_CONFIG_HOME="$T/config" XDG_DATA_HOME="$T/data" RENAME_EXPECT_AUTHOR="Rena Testa" BPSS_TEST_SCRIPT="$HERE/ui_rename.py" BPSS_TEST_DELAY=1500
if [ "$1" = installed ]; then
  v=$(bpss-slides --version); echo "bpss-slides --version: $v"; echo "$v" | grep -q "^Presentations " || rc=1
  ( cd / && timeout ${UI_TIMEOUT:-200} bpss-slides ) || rc=1
  test -f /usr/share/applications/org.bpss.Slides.desktop && grep -q '^Name=Presentations' /usr/share/applications/org.bpss.Slides.desktop || { echo "FAIL desktop file"; rc=1; }
  grep -q '^Comment=Part of the Basic Productivity Software Suite' /usr/share/applications/org.bpss.Slides.desktop || { echo "FAIL desktop comment"; rc=1; }
  grep -q 'presentationml.presentation=org.bpss.Slides.desktop' /usr/share/applications/mimeinfo.cache || { echo "FAIL MIME handler"; rc=1; }
  test -e /usr/share/icons/hicolor/48x48/apps/bpss-slides.png || { echo "FAIL icon"; rc=1; }
  ls /usr/share/applications | grep -qE "org.folio.(Show|Deliver).desktop" && { echo "FAIL an old desktop file is still installed"; rc=1; }
else
  export BPSS_SLIDES_SHARE="$HERE/../share"
  ( cd "$HERE/../app" && timeout ${UI_TIMEOUT:-200} python3 -m bpss_slides ) || rc=1
fi
test -f "$T/data/bpss-slides/recovery/keep.txt" && echo "ok   recovery copies carried over" || { echo "FAIL recovery copies"; rc=1; }
grep -q 'presentation=org.bpss.Slides.desktop;' "$T/data/applications/mimeapps.list" && ! grep -qi "folio" "$T/data/applications/mimeapps.list" \
  && echo "ok   file-type defaults moved" || { echo "FAIL file-type defaults"; cat "$T/data/applications/mimeapps.list"; rc=1; }
rm -rf "$T"
[ $rc = 0 ] && echo "RENAME all passed" || echo "RENAME FAILED"
exit $rc
