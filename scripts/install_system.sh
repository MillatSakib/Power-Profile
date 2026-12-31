#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Please run as root (e.g. sudo ./scripts/install_system.sh [group])" >&2
  exit 1
fi

ALLOWED_GROUP="${1:-${SUDO_USER:-}}"
if [[ -z "${ALLOWED_GROUP}" ]]; then
  ALLOWED_GROUP="sudo"
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
INSTALL_DIR="/opt/tdp-controller"

echo "[TDP Controller] Installing runtime into ${INSTALL_DIR}..."
mkdir -p "${INSTALL_DIR}" /etc/tdp-controller /run/tdp-controller
rm -rf "${INSTALL_DIR}/tdp_controller"
cp -r "${PROJECT_DIR}/tdp_controller" "${INSTALL_DIR}/tdp_controller"
cp "${PROJECT_DIR}/tdpctl" "${INSTALL_DIR}/tdpctl"
chmod 755 "${INSTALL_DIR}/tdpctl"

cat > /usr/local/bin/tdp-controllerd <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/tdp-controller")
from tdp_controller.daemon import main
if __name__ == "__main__":
    raise SystemExit(main())
EOF
chmod 755 /usr/local/bin/tdp-controllerd

cat > /usr/local/bin/tdpctl <<'EOF'
#!/usr/bin/python3
import sys
sys.path.insert(0, "/opt/tdp-controller")
from tdp_controller.cli import main
if __name__ == "__main__":
    raise SystemExit(main())
EOF
chmod 755 /usr/local/bin/tdpctl

cat > /etc/systemd/system/tdp-controllerd.service <<EOF
[Unit]
Description=TDP Controller Hardware Power Limit Daemon
After=local-fs.target

[Service]
Type=simple
Environment=TDP_ALLOWED_GROUP=${ALLOWED_GROUP}
ExecStart=/usr/local/bin/tdp-controllerd --group ${ALLOWED_GROUP}
Restart=on-failure
RestartSec=2
NoNewPrivileges=true
ProtectHome=read-only
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

# Automatically re-apply saved power limits after suspend/hibernate resume
if [[ -d /lib/systemd/system-sleep ]]; then
  cat > /lib/systemd/system-sleep/tdp-controller <<'EOF'
#!/usr/bin/env bash
if [[ "$1" == "post" ]]; then
  /usr/local/bin/tdp-controllerd --restore >/dev/null 2>&1 || true
fi
EOF
  chmod 755 /lib/systemd/system-sleep/tdp-controller
fi

cat > /usr/share/polkit-1/actions/io.github.sakib.tdpcontroller.apply.policy <<'EOF'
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
    <annotate key="org.freedesktop.policykit.exec.path">/usr/local/bin/tdp-controllerd</annotate>
  </action>
</policyconfig>
EOF

systemctl daemon-reload
systemctl enable --now tdp-controllerd.service
echo "[TDP Controller] Installed and started tdp-controllerd for group '${ALLOWED_GROUP}'."
