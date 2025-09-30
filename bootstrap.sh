#!/usr/bin/env bash
set -euo pipefail

# PiOLED (SSD1306 128x64) one-command installer
# Usage:
#   cd ~/pioled_setup && sudo bash bootstrap.sh

APP_NAME="pi-oled-app"
APP_DIR="/opt/${APP_NAME}"
SERVICE_NAME="pi-oled.service"

REAL_USER="${SUDO_USER:-${USER}}"
REAL_HOME="$(getent passwd "$REAL_USER" | cut -d: -f6)"

echo "Running as $(whoami); target user: ${REAL_USER}"
echo "Installing system packages..."

export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip i2c-tools git fonts-dejavu-core

enable_i2c() {
  local cfg1="/boot/firmware/config.txt"
  local cfg2="/boot/config.txt"
  if [ -f "$cfg1" ]; then
    CFG="$cfg1"
  else
    CFG="$cfg2"
  fi
  echo "Config file: $CFG"
  if ! grep -q "^dtparam=i2c_arm=on" "$CFG"; then
    echo "Enabling I2C in $CFG"
    printf "\n# Enable I2C for PiOLED\ndtparam=i2c_arm=on\n" >> "$CFG"
  else
    echo "I2C already enabled in $CFG"
  fi

  if ! grep -q "^i2c-dev" /etc/modules || [ ! -f /etc/modules ]; then
    echo "Adding i2c-dev to /etc/modules"
    echo "i2c-dev" >> /etc/modules
  fi

  usermod -aG i2c "$REAL_USER" || true
}
enable_i2c

echo "Installing app to ${APP_DIR}"
mkdir -p "$APP_DIR"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"
rsync -a --delete "$SRC_DIR/" "$APP_DIR/"

echo "Creating virtual environment..."
python3 -m venv "${APP_DIR}/.venv"
source "${APP_DIR}/.venv/bin/activate"
pip install --upgrade pip
pip install -r "${APP_DIR}/requirements.txt"

UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}"
cat > "$UNIT_PATH" <<'UNIT'
[Unit]
Description=PiOLED display app (SSD1306 128x64)
After=multi-user.target

[Service]
Type=simple
User=__USER__
WorkingDirectory=__APPDIR__
EnvironmentFile=__APPDIR__/.env
ExecStart=__APPDIR__/.venv/bin/python __APPDIR__/app.py
Restart=always
RestartSec=2
SupplementaryGroups=i2c

[Install]
WantedBy=multi-user.target
UNIT

sed -i "s|__USER__|${REAL_USER}|g; s|__APPDIR__|${APP_DIR}|g" "$UNIT_PATH"

chown -R "${REAL_USER}:${REAL_USER}" "$APP_DIR"
chmod +x "${APP_DIR}/app.py" || true

systemctl daemon-reload
systemctl enable --now "${SERVICE_NAME}"

echo ""
echo "------------------------------------------------------------"
echo " Setup complete."
echo " • App dir: ${APP_DIR}"
echo " • Service: ${SERVICE_NAME}"
echo " • Logs:    sudo journalctl -u ${SERVICE_NAME} -f"
echo " • To update CSV, replace file at ${APP_DIR}/data/tuvalu_satellite_passes.csv"
echo "            and sudo systemctl restart ${SERVICE_NAME}"
echo " A reboot is recommended if this is the first time enabling I2C."
echo "------------------------------------------------------------"
