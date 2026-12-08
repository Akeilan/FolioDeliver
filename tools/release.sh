#!/bin/bash
# Presentations release checks: engine tests, UI tests (source), the rename test, the .deb, the
# move from the last release under the old name and the installed tests on jammy, nolo and noble,
# Wayland on noble.   XD=<display> tools/release.sh
set -u
R=$(cd "$(dirname "$0")/.." && pwd)
V=$(sed -n 's/^Version: //p' $R/packaging/DEBIAN/control)
OLDDEB=${OLDDEB:-/home/claude/suite-debs/folio-show_0.13.0_amd64.deb}
/home/claude/mounts.sh
cp $R/engine/out/slides_core.so /srv/jammy/tmp/slides_core.so
rsync -a --delete --exclude target --exclude .git $R/ /srv/jammy/src/fdl/
echo "== engine"
chroot /srv/jammy bash -c "cd /src/fdl; for t in tests/test_engine*.py; do PYTHONPATH=/tmp python3 \$t | grep -E '^FAIL|passed|FAILED'; done"
echo "== ui (source)"
chroot /srv/jammy bash -c "cd /src/fdl; for u in ${UI_TESTS:-ui_basic.py ui_more.py ui_anim.py ui_review.py ui_master.py ui_show2.py ui_objects.py ui_media.py ui_b3.py ui_ink_replay.py ui_backlog12.py}; do echo \$u; DISPLAY=:${XD:-99} UI_TIMEOUT=300 sh tests/run_ui.sh \$u 2>&1 | grep -E '^FAIL|UI all|UI FAILED|Traceback'; done"
echo "== rename (source)"
chroot /srv/jammy bash -c "cd /src/fdl; DISPLAY=:${XD:-99} PYTHONPATH=/tmp sh tests/rename_test.sh 2>&1 | grep -E '^FAIL|RENAME|Traceback'"
echo "== themes (X2-01)"
chroot /srv/jammy bash -c "cd /src/fdl; DISPLAY=:${XD:-99} UI_TIMEOUT=1200 sh tests/theme_run.sh 2>&1 | grep -E '^-- |^FAIL|UI all|UI FAILED|Traceback'"
echo "== walk"
chroot /srv/jammy bash -c "cd /src/fdl; DISPLAY=:${XD:-99} UI_TIMEOUT=900 timeout 950 sh tests/run_ui.sh command_walk.py 2>&1 | grep -E 'WALK|Traceback|^  - '"
cp /srv/jammy/tmp/slides-command-walk.tsv $R/docs/command-walk.tsv 2>/dev/null
echo "not available: $(grep -c NOT_YET $R/docs/command-walk.tsv)"
echo "== deb"
sh $R/build-deb.sh /home/claude/out >/dev/null && ls -la /home/claude/out/bpss-slides_${V}_amd64.deb
echo "== X4-05: against the app it replaces"
OLD_SRC=${OLD_SRC:-/home/claude/bpss-tools/old-slides} bash /home/claude/bpss-suite/tools/compare-release.sh bpss-slides /home/claude/bpss-slides /home/claude/out/bpss-slides_${V}_amd64.deb $OLDDEB || \
  echo "X4-05 FAILED: this candidate shows less than the app it replaces"
for m in /srv/jammy /srv/nolo /srv/noble; do
  cp /home/claude/out/bpss-slides_${V}_amd64.deb $OLDDEB $m/tmp/
  echo "== from $(basename $OLDDEB) in $m"
  # over the last release under the old name (which this replaces), then a clean install
  flock /home/claude/.dpkg.lock chroot $m bash -c "export DEBIAN_FRONTEND=noninteractive
    dpkg -r bpss folio-studio >/dev/null 2>&1; dpkg --force-depends -P bpss-slides folio-show folio-deliver >/dev/null 2>&1
    apt-get install -y -q /tmp/$(basename $OLDDEB) >/dev/null 2>&1
    echo \"before: \$(dpkg-query -W -f='\${Package} \${Version}' folio-show 2>/dev/null)\"
    apt-get install -y -q /tmp/bpss-slides_${V}_amd64.deb >/tmp/up.log 2>&1 || { echo FAIL install; tail -5 /tmp/up.log; }
    dpkg -l folio-show 2>/dev/null | grep -q '^ii' && echo 'FAIL the old package is still installed' || echo 'old package removed: ok'
    [ -d /usr/lib/folio-show ] && echo 'FAIL the old folder was left behind'
    dpkg -r bpss-slides >/dev/null 2>&1; apt-get install -y -q /tmp/bpss-slides_${V}_amd64.deb >/tmp/up.log 2>&1 || { echo FAIL install; tail -5 /tmp/up.log; }
    dpkg -l bpss-slides | tail -1 | awk '{print \$1, \$3}'; bpss-slides --version"
  rm -rf $m/tmp/fdltests; mkdir -p $m/tmp/fdltests; cp -r $R/tests/* $m/tmp/fdltests/
  echo "== installed in $m"
  chroot $m bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} sh rename_test.sh installed 2>&1 | grep -E '^FAIL|RENAME|Traceback|--version'"
  for u in ${INST_TESTS:-ui_basic.py ui_review.py ui_master.py ui_show2.py ui_objects.py ui_media.py ui_b3.py ui_backlog12.py}; do
    chroot $m bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} UI_TIMEOUT=300 sh run_installed.sh /tmp/fdltests/$u 2>&1 | grep -E '^FAIL|UI all|UI FAILED|Traceback'"
  done
  chroot $m bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} UI_TIMEOUT=1200 sh theme_run.sh run_installed.sh 2>&1 | grep -E '^-- |^FAIL|UI all|UI FAILED|Traceback'"
done
echo "== Wayland (Weston) on 24.04: rename and desktop themes"
cp /home/claude/bpss-suite/tests/wl.sh /srv/noble/tmp/wl.sh
chroot /srv/noble bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} /tmp/wl.sh sh rename_test.sh installed 2>&1 | grep -E '^FAIL|RENAME|Traceback'"
chroot /srv/noble bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} UI_TIMEOUT=600 /tmp/wl.sh sh run_installed.sh /tmp/fdltests/ui_backlog12.py 2>&1 | grep -E '^FAIL|UI all|UI FAILED|Traceback'"
chroot /srv/noble bash -c "cd /tmp/fdltests; DISPLAY=:${XD:-99} UI_TIMEOUT=1200 /tmp/wl.sh sh theme_run.sh run_installed.sh 2>&1 | grep -E '^-- |^FAIL|UI all|UI FAILED|checks|Traceback'"
echo "== release done"
