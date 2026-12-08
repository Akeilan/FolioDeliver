#!/bin/sh
# Builds bpss-slides_<version>_amd64.deb from this tree: the Python UI (app/), the Rust
# engine (engine/, built with engine/build-jammy.sh into engine/out/slides_core.so), the
# template and the icon set (share/).
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(sed -n 's/^Version: //p' "$HERE/packaging/DEBIAN/control")"
APPV="$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$HERE/app/bpss_slides/__init__.py")"
[ "$VERSION" = "$APPV" ] || { echo "version mismatch: control $VERSION, app $APPV"; exit 1; }
OUT="${1:-$HERE}"
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
cp -a "$HERE/packaging/root/." "$STAGE/"
mkdir -p "$STAGE/usr/lib/bpss-slides" "$STAGE/usr/share/bpss-slides"
cp -a "$HERE/app/bpss_slides" "$STAGE/usr/lib/bpss-slides/"
find "$STAGE/usr/lib/bpss-slides" -name '__pycache__' -prune -exec rm -rf {} +
ENGINE="${BPSS_SLIDES_ENGINE:-$HERE/engine/out/slides_core.so}"
[ -f "$ENGINE" ] || { echo "no engine at $ENGINE: run engine/build-jammy.sh" >&2; exit 1; }
# A package built from an engine older than its own source ships work that never reaches anyone
# and cannot be told apart from work that was never done: Sheet carried a three-week-old engine
# that way. Refuse it rather than ship it.
STALE="$(find "$HERE/engine/src" "$HERE/engine/Cargo.toml" -newer "$ENGINE" 2>/dev/null | head -5)"
[ -z "$STALE" ] || { echo "the engine binary is older than its own source:" >&2
  echo "$STALE" | sed 's#^#  #' >&2
  echo "run engine/build-jammy.sh first (or set BPSS_SLIDES_ENGINE)" >&2; exit 1; }
install -m 644 "$ENGINE" "$STAGE/usr/lib/bpss-slides/slides_core.so"
cp -a "$HERE/share/templates" "$HERE/share/iconset" "$STAGE/usr/share/bpss-slides/"
mkdir -p "$STAGE/usr/share/doc/bpss-slides"
cp "$HERE/NOTICE" "$STAGE/usr/share/doc/bpss-slides/NOTICE"
mkdir -p "$STAGE/DEBIAN"
cp "$HERE/packaging/DEBIAN/"* "$STAGE/DEBIAN/"
chmod 755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/prerm" "$STAGE/DEBIAN/postrm"
SIZE="$(du -sk "$STAGE" | cut -f1)"
sed -i "s/^Installed-Size: .*/Installed-Size: $SIZE/" "$STAGE/DEBIAN/control"
dpkg-deb --root-owner-group --build -Zxz "$STAGE" "$OUT/bpss-slides_${VERSION}_amd64.deb"
echo "Built $OUT/bpss-slides_${VERSION}_amd64.deb"

