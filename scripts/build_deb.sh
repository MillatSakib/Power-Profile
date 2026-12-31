#!/usr/bin/env bash
set -euo pipefail

# Build a Debian (.deb) package for TDP Controller.
# Usage: ./scripts/build_deb.sh [optional-output-dir]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${1:-${PROJECT_DIR}/dist}"

PKG_NAME="tdp-controller"
APP_ID="io.github.sakib.TdpController"
ARCH="all"

if ! command -v dpkg-deb >/dev/null 2>&1; then
  echo "Error: dpkg-deb not found. Install dpkg first (sudo apt install dpkg)." >&2
  exit 1
fi

# Read single-source-of-truth version from tdp_controller/__init__.py
VERSION="$(/usr/bin/python3 -c '
import re, pathlib
txt = pathlib.Path("'"${PROJECT_DIR}/tdp_controller/__init__.py"'").read_text(encoding="utf-8")
m = re.search(r"APP_VERSION\s*=\s*\"([^\"]+)\"", txt)
print(m.group(1) if m else "1.0.0")
')"

# Allow optional override via VERSION env var
VERSION="${DEB_VERSION:-${VERSION}}"
DEB_FILE="${OUT_DIR}/${PKG_NAME}_${VERSION}_${ARCH}.deb"

STAGE_ROOT="$(mktemp -d)"
PKG_DIR="${STAGE_ROOT}/${PKG_NAME}_${VERSION}_${ARCH}"

cleanup() {
  rm -rf "${STAGE_ROOT}"
}
trap cleanup EXIT

echo "[build_deb] Building ${PKG_NAME} v${VERSION} (${ARCH})..."

# Directory skeleton
mkdir -p \
  "${PKG_DIR}/DEBIAN" \
  "${PKG_DIR}/opt/tdp-controller/tdp_controller" \
  "${PKG_DIR}/opt/tdp-controller/assets" \
  "${PKG_DIR}/opt/tdp-controller/scripts" \
  "${PKG_DIR}/usr/bin" \
  "${PKG_DIR}/usr/share/applications" \
  "${PKG_DIR}/usr/share/icons/hicolor/scalable/apps" \
  "${PKG_DIR}/usr/share/icons/hicolor/256x256/apps" \
  "${PKG_DIR}/usr/share/icons/hicolor/512x512/apps" \
  "${PKG_DIR}/usr/share/polkit-1/actions" \
  "${PKG_DIR}/lib/systemd/system" \
  "${PKG_DIR}/lib/systemd/system-sleep" \
  "${PKG_DIR}/etc/tdp-controller"

# Copy Python application cleanly (exclude __pycache__, *.pyc, *.pyo)
cp -r "${PROJECT_DIR}/tdp_controller/"* "${PKG_DIR}/opt/tdp-controller/tdp_controller/"
find "${PKG_DIR}/opt/tdp-controller/tdp_controller" -type d -name "__pycache__" -exec rm -rf {} +
find "${PKG_DIR}/opt/tdp-controller/tdp_controller" -type f \( -name "*.pyc" -o -name "*.pyo" \) -delete

cp "${PROJECT_DIR}/main.py" "${PKG_DIR}/opt/tdp-controller/main.py"
cp "${PROJECT_DIR}/tdpctl" "${PKG_DIR}/opt/tdp-controller/tdpctl"
cp "${PROJECT_DIR}/scripts/tdp-controller-helper" "${PKG_DIR}/opt/tdp-controller/scripts/tdp-controller-helper"
cp "${PROJECT_DIR}/scripts/install_system.sh" "${PKG_DIR}/opt/tdp-controller/scripts/install_system.sh"
chmod 0755 \
  "${PKG_DIR}/opt/tdp-controller/main.py" \
  "${PKG_DIR}/opt/tdp-controller/tdpctl" \
  "${PKG_DIR}/opt/tdp-controller/scripts/tdp-controller-helper" \
  "${PKG_DIR}/opt/tdp-controller/scripts/install_system.sh"

# Assets & desktop icons
cp "${PROJECT_DIR}/assets/tdp-controller.svg" "${PKG_DIR}/opt/tdp-controller/assets/tdp-controller.svg"
cp "${PROJECT_DIR}/assets/tdp-controller.svg" "${PKG_DIR}/usr/share/icons/hicolor/scalable/apps/${APP_ID}.svg"

# Generate PNG icons if missing, or copy existing
if [[ -f "${PROJECT_DIR}/assets/tdp-controller-256.png" ]]; then
  cp "${PROJECT_DIR}/assets/tdp-controller-256.png" "${PKG_DIR}/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
  chmod 0644 "${PKG_DIR}/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
fi
if [[ -f "${PROJECT_DIR}/assets/tdp-controller-512.png" ]]; then
  cp "${PROJECT_DIR}/assets/tdp-controller-512.png" "${PKG_DIR}/usr/share/icons/hicolor/512x512/apps/${APP_ID}.png"
  chmod 0644 "${PKG_DIR}/usr/share/icons/hicolor/512x512/apps/${APP_ID}.png"
fi

# /usr/bin launchers
cat > "${PKG_DIR}/usr/bin/tdp-controller" <<'EOF'
#!/usr/bin/env bash
unset QT_PLUGIN_PATH
exec /usr/bin/python3 /opt/tdp-controller/main.py "$@"
EOF

cat > "${PKG_DIR}/usr/bin/tdpctl" <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/tdp-controller")
from tdp_controller.cli import main
if __name__ == "__main__":
    raise SystemExit(main())
EOF

cat > "${PKG_DIR}/usr/bin/tdp-controllerd" <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/tdp-controller")
from tdp_controller.daemon import main
if __name__ == "__main__":
    raise SystemExit(main())
EOF

chmod 0755 \
  "${PKG_DIR}/usr/bin/tdp-controller" \
  "${PKG_DIR}/usr/bin/tdpctl" \
  "${PKG_DIR}/usr/bin/tdp-controllerd"

# Desktop entry
cat > "${PKG_DIR}/usr/share/applications/${APP_ID}.desktop" <<EOF
[Desktop Entry]
Name=TDP Controller
Comment=CPU TDP & PL1/PL2 Power Profile Controller
Exec=/usr/bin/tdp-controller
Icon=${APP_ID}
Terminal=false
Type=Application
Categories=System;Utility;HardwareSettings;
Keywords=TDP;CPU;Power;UPS;PL1;PL2;RAPL;MSR;
StartupWMClass=${APP_ID}
EOF
chmod 0644 "${PKG_DIR}/usr/share/applications/${APP_ID}.desktop"

# Systemd service (reads allowed group from /etc/default/tdp-controllerd)
cat > "${PKG_DIR}/lib/systemd/system/tdp-controllerd.service" <<'EOF'
[Unit]
Description=TDP Controller Hardware Power Limit Daemon
After=local-fs.target

[Service]
Type=simple
Environment=TDP_ALLOWED_GROUP=sudo
EnvironmentFile=-/etc/default/tdp-controllerd
ExecStart=/usr/bin/tdp-controllerd
Restart=on-failure
RestartSec=2
NoNewPrivileges=true
ProtectHome=read-only
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF
chmod 0644 "${PKG_DIR}/lib/systemd/system/tdp-controllerd.service"

# Resume-from-suspend hook to restore saved power limits automatically
cat > "${PKG_DIR}/lib/systemd/system-sleep/tdp-controller" <<'EOF'
#!/usr/bin/env bash
if [[ "$1" == "post" ]]; then
  /usr/bin/tdp-controllerd --restore >/dev/null 2>&1 || true
fi
EOF
chmod 0755 "${PKG_DIR}/lib/systemd/system-sleep/tdp-controller"

# Polkit action policy
cat > "${PKG_DIR}/usr/share/polkit-1/actions/io.github.sakib.tdpcontroller.apply.policy" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC
 "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig>
  <vendor>TDP Controller</vendor>
  <action id="io.github.sakib.tdpcontroller.apply">
    <description>Update CPU TDP power limits</description>
    <message>Authentication is required to update CPU power limits (PL1/PL2).</message>
    <defaults>
      <allow_any>auth_admin</allow_any>
      <allow_inactive>auth_admin</allow_inactive>
      <allow_active>auth_admin_keep</allow_active>
    </defaults>
    <annotate key="org.freedesktop.policykit.exec.path">/usr/bin/tdp-controllerd</annotate>
  </action>
</policyconfig>
EOF
chmod 0644 "${PKG_DIR}/usr/share/polkit-1/actions/io.github.sakib.tdpcontroller.apply.policy"

# Compute accurate Installed-Size in KiB
INSTALLED_SIZE="$(du -sk "${PKG_DIR}" | awk '{print $1}')"

# DEBIAN/control
cat > "${PKG_DIR}/DEBIAN/control" <<EOF
Package: ${PKG_NAME}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${INSTALLED_SIZE}
Depends: python3, python3-gi, python3-cairo, python3-psutil, gir1.2-gtk-4.0, gir1.2-adw-1, gir1.2-gdkpixbuf-2.0, librsvg2-common, pkexec, systemd
Recommends: msr-tools, upower
Maintainer: Sakib <sakib@localhost>
Description: Native GTK4 CPU TDP & PL1/PL2 Power Profile Controller
 Desktop utility for Ubuntu Linux to monitor live CPU wattage, core clocks,
 temperature, and active PL1/PL2/Tau limits, and switch power profiles
 instantaneously (ideal for extending UPS backup during power outages).
 Includes the tdp-controllerd daemon for passwordless switching and automatic
 restore on boot and resume from suspend, plus the tdpctl CLI.
EOF
chmod 0644 "${PKG_DIR}/DEBIAN/control"

# DEBIAN/postinst
cat > "${PKG_DIR}/DEBIAN/postinst" <<'EOF'
#!/usr/bin/env bash
set -e

if [ "$1" = "configure" ]; then
  if [ ! -f /etc/default/tdp-controllerd ]; then
    ALLOWED_GROUP="sudo"
    if [ -n "${SUDO_USER:-}" ] && id -gn "${SUDO_USER}" >/dev/null 2>&1; then
      ALLOWED_GROUP="$(id -gn "${SUDO_USER}")"
    fi
    cat > /etc/default/tdp-controllerd <<CONF
# Group allowed to send profile switch commands via /run/tdp-controller/tdp.sock
TDP_ALLOWED_GROUP=${ALLOWED_GROUP}
CONF
    chmod 0644 /etc/default/tdp-controllerd
  fi

  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || true
    systemctl enable --now tdp-controllerd.service >/dev/null 2>&1 || true
  fi

  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
  fi
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
  fi
fi

exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/postinst"

# DEBIAN/prerm
cat > "${PKG_DIR}/DEBIAN/prerm" <<'EOF'
#!/usr/bin/env bash
set -e

if [ "$1" = "remove" ] && [ -d /run/systemd/system ]; then
  systemctl stop tdp-controllerd.service >/dev/null 2>&1 || true
  systemctl disable tdp-controllerd.service >/dev/null 2>&1 || true
fi

exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/prerm"

# DEBIAN/postrm
cat > "${PKG_DIR}/DEBIAN/postrm" <<'EOF'
#!/usr/bin/env bash
set -e

if [ "$1" = "remove" ] || [ "$1" = "purge" ]; then
  rm -rf /run/tdp-controller
  if [ -d /run/systemd/system ]; then
    systemctl daemon-reload >/dev/null 2>&1 || true
  fi
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
  fi
fi

if [ "$1" = "purge" ]; then
  rm -rf /etc/tdp-controller
  rm -f /etc/default/tdp-controllerd
fi

exit 0
EOF
chmod 0755 "${PKG_DIR}/DEBIAN/postrm"

# Normalize directory & file permissions cleanly
find "${PKG_DIR}" -type d -exec chmod 0755 {} +

# Build .deb with root:root ownership cleanly without requiring sudo
mkdir -p "${OUT_DIR}"
dpkg-deb --build --root-owner-group "${PKG_DIR}" "${DEB_FILE}"

echo ""
echo "[build_deb] Done! Created:"
echo "  ${DEB_FILE}"
echo ""
echo "Install with:"
echo "  sudo apt install ./$(basename "${DEB_FILE}")"
echo "  # or: sudo dpkg -i ${DEB_FILE}"
