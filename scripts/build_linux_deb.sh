#!/usr/bin/env bash
# DeskDrawer Linux (Debian/Ubuntu) build script.
#
# Builds a self-contained onedir bundle with PyInstaller and wraps it into a .deb:
#   /opt/deskdrawer/{DeskDrawer,_internal,data,Plugin,LICENSE,THIRD_PARTY_NOTICES.md}
#   /usr/bin/deskdrawer -> /opt/deskdrawer/DeskDrawer
#   /usr/share/applications/deskdrawer.desktop
#   /usr/share/icons/hicolor/256x256/apps/deskdrawer.png
#
# Environment overrides:
#   PYTHON=python3        interpreter used to create the build venv
#   WORKDIR=../build-deb  build/venv/staging directory (outside the repo by default)
#   OUTDIR=../dist-deb    output directory for the .deb
#   VENV=...              reuse an existing build venv
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-python3}"
WORKDIR="${WORKDIR:-$ROOT/../build-deb}"
OUTDIR="${OUTDIR:-$ROOT/../dist-deb}"
VENV="${VENV:-$WORKDIR/venv}"
VENV_PY="$VENV/bin/python"
APP_NAME="DeskDrawer"
INSTALL_DIR="/opt/deskdrawer"

if [ "$(uname -s)" != "Linux" ]; then
  echo "This script must be run on Linux (dpkg-deb is required)." >&2
  exit 1
fi
for tool in dpkg-deb tar awk; do
  command -v "$tool" >/dev/null 2>&1 || { echo "Missing required tool: $tool" >&2; exit 1; }
done

mkdir -p "$WORKDIR" "$OUTDIR"

if [ ! -x "$VENV_PY" ]; then
  echo "[DeskDrawer] Creating build venv: $VENV"
  "$PYTHON" -m venv "$VENV"
  "$VENV_PY" -m pip install --upgrade pip
  (cd "$ROOT" && "$VENV_PY" -m pip install -e ".[dev]" pyinstaller)
else
  if ! "$VENV_PY" -c "import PySide6, PyInstaller" >/dev/null 2>&1; then
    (cd "$ROOT" && "$VENV_PY" -m pip install -e ".[dev]" pyinstaller)
  fi
fi

DEB_VERSION="$("$VENV_PY" - "$ROOT" <<'PY'
import re, sys, tomllib
from pathlib import Path
project = tomllib.load(open(Path(sys.argv[1]) / "pyproject.toml", "rb"))["project"]
raw = str(project["version"])
m = re.match(r"^(\d+(?:\.\d+)*)(a|b|rc)(\d+)$", raw)
if m:
    stages = {"a": "alpha", "b": "beta", "rc": "rc"}
    print(f"{m.group(1)}~{stages[m.group(2)]}.{m.group(3)}")
else:
    print(raw.replace("-", "~"))
PY
)"

MACHINE="$(uname -m)"
case "$MACHINE" in
  x86_64|amd64) DEB_ARCH="amd64"; CPU_TAG="x64" ;;
  aarch64|arm64) DEB_ARCH="arm64"; CPU_TAG="arm64" ;;
  *) echo "Unsupported architecture: $MACHINE" >&2; exit 1 ;;
esac

DIST="$WORKDIR/pyinstaller-dist"
WORK="$WORKDIR/pyinstaller-work"
SPEC="$WORKDIR/pyinstaller-spec"
STAGE="$WORKDIR/stage"
rm -rf "$DIST" "$WORK" "$SPEC" "$STAGE"
mkdir -p "$WORK" "$SPEC"

echo "[DeskDrawer] Building $APP_NAME $DEB_VERSION for $DEB_ARCH with PyInstaller..."
PYI_ARGS=(
  --noconfirm --clean --onedir --windowed
  --name "$APP_NAME"
  --paths "$ROOT/src"
  --collect-all RinUI
  --collect-submodules desktop_drawer
  --add-data "$ROOT/src/desktop_drawer:desktop_drawer"
  --distpath "$DIST"
  --workpath "$WORK"
  --specpath "$SPEC"
  "$ROOT/src/desktop_drawer/__main__.py"
)
(cd "$WORKDIR" && "$VENV_PY" -m PyInstaller "${PYI_ARGS[@]}")

APP="$STAGE$INSTALL_DIR"
mkdir -p "$APP"
cp -a "$DIST/$APP_NAME/." "$APP/"
find "$APP" -type d -name '__pycache__' -prune -exec rm -rf {} +

# Fresh default data (exclude runtime-only user data)
rm -rf "$APP/data" "$APP/.cache" "$APP/logs"
mkdir -p "$APP/data" "$APP/Plugin"
tar -C "$ROOT/data" \
  --exclude='./plugins' \
  --exclude='./modules/launcher/shortcuts' \
  --exclude='*.bak' --exclude='*.bak.*' --exclude='*.tmp' \
  -cf - . | tar -C "$APP/data" -xf -
cp "$ROOT/LICENSE" "$ROOT/THIRD_PARTY_NOTICES.md" "$APP/"
if [ -f "$ROOT/Plugin/README.md" ]; then
  cp "$ROOT/Plugin/README.md" "$APP/Plugin/README.md"
fi

mkdir -p "$STAGE/usr/bin" "$STAGE/usr/share/applications" \
  "$STAGE/usr/share/icons/hicolor/256x256/apps" "$STAGE/DEBIAN"
ln -s "$INSTALL_DIR/$APP_NAME" "$STAGE/usr/bin/deskdrawer"
install -m 0644 "$ROOT/packaging/linux/deskdrawer.desktop" "$STAGE/usr/share/applications/deskdrawer.desktop"
install -m 0644 "$ROOT/src/desktop_drawer/assets/icons/dr_icon.png" "$STAGE/usr/share/icons/hicolor/256x256/apps/deskdrawer.png"

INSTALLED_KB="$(du -sk "$STAGE/opt" "$STAGE/usr" | awk '{s+=$1} END {print s}')"
DEB_DEPENDS="libc6, libegl1, libgl1, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-shape0, libxcb-xfixes0, libxcb-xinerama0, libxcb-xkb1, libxcb-render0, libxcb-shm0, libxcb-sync1, libfontconfig1, libfreetype6, libdbus-1-3, libglib2.0-0, xdg-utils, fonts-noto-cjk | fonts-wqy-zenhei | fonts-wqy-microhei"

cat > "$STAGE/DEBIAN/control" <<EOF
Package: deskdrawer
Version: $DEB_VERSION
Section: utils
Priority: optional
Architecture: $DEB_ARCH
Maintainer: ETO-1248 <wsa7089@163.com>
Installed-Size: $INSTALLED_KB
Depends: $DEB_DEPENDS
Recommends: gnome-shell-extension-appindicator | libayatana-appindicator3-1
Description: non-intrusive right-side drawer for classroom displays
 DeskDrawer places compact information cards in frameless drawers along the
 right edge of the screen. It is designed for classroom big screens and PCs.
 This package bundles its PySide6 runtime and does not require a separate
 Python environment.
EOF

cat > "$STAGE/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
EOF
cat > "$STAGE/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
exit 0
EOF
chmod 0755 "$STAGE/DEBIAN/postinst" "$STAGE/DEBIAN/postrm"

OUT="$OUTDIR/DeskDrawer-Linux-${CPU_TAG}.deb"
rm -f "$OUT"
dpkg-deb --root-owner-group --build "$STAGE" "$OUT" >/dev/null
echo "[DeskDrawer] Built: $OUT"
