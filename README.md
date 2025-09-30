# Raspberry Pi + 1.3" OLED (SSD1306 128×64) — Gallery Setup

This bundle installs everything needed to run a looping Python script on a 1.3" 128×64 OLED (SSD1306) over I²C, starting automatically at boot.

## What this sets up
- Enables I²C on the Raspberry Pi
- Installs Python deps in a venv
- Deploys app to `/opt/pi-oled-app`
- Creates `pi-oled.service` (systemd) so the app runs on boot and auto-restarts
- Reads a CSV of satellite passes and shows the **next pass per atoll**

---

## Hardware Setup (Order of Operations)
1. **Power OFF** the Pi.
2. **Connect the OLED** (SSD1306 128×64 STEMMA QT / Qwiic): use I²C pins
   - SDA → GPIO2 (pin 3)
   - SCL → GPIO3 (pin 5)
   - 3V3 → pin 1
   - GND → pin 6
   (If using a STEMMA QT-to-jumper cable, match SDA, SCL, 3V, GND.)
3. Insert the microSD with Raspberry Pi OS.
4. **Power ON** the Pi and log in (local or via SSH).

## Copy & Unzip (Where to put files)
We recommend placing the bundle in your home and unzipping into `~/pioled_setup`:
```bash
mkdir -p ~/pioled_setup
unzip ~/pioled_setup_bundle_v2.zip -d ~/pioled_setup
cd ~/pioled_setup
```

## Install (One Command)
```bash
sudo bash bootstrap.sh
```

The installer will enable I²C, install dependencies, copy the app to `/opt/pi-oled-app`, and start the service.

## First-Time I²C
If this is the first time enabling I²C on this Pi, **reboot once**:
```bash
sudo reboot
```

## Verify
- Detect the OLED on I²C (should show `3c`):
  ```bash
  i2cdetect -y 1
  ```
- View live logs:
  ```bash
  sudo journalctl -u pi-oled.service -f
  ```

## Configure (edit `.env`)
Edit `/opt/pi-oled-app/.env` to tweak screen, loop, time zone, and CSV path:
```
WIDTH=128
HEIGHT=64
I2C_ADDR=0x3C
CSV_PATH=/opt/pi-oled-app/data/tuvalu_satellite_passes.csv
TZ_NAME=UTC
PAGE_DURATION=4
SCROLL_SPEED=0
FONT_PATH=/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf
FONT_SIZE=11
SHOW_CLOCK=1
```
Then restart:
```bash
sudo systemctl restart pi-oled.service
```

## Updating the CSV (new satellite metadata)
1. Replace the file at `/opt/pi-oled-app/data/tuvalu_satellite_passes.csv` with the new CSV.
2. Make sure columns are: `Atoll, Date_Time, Altitude (deg), Azimuth (deg), Distance (km), Velocity (km/s)`
3. Restart the service:
   ```bash
   sudo systemctl restart pi-oled.service
   ```
The app parses `Date_Time`, filters to **upcoming** rows, and shows the **next pass per atoll** in time order.

## Service Management
```bash
sudo systemctl restart pi-oled.service
sudo systemctl stop pi-oled.service
sudo systemctl disable pi-oled.service
sudo journalctl -u pi-oled.service -f
```

## Uninstall
```bash
sudo systemctl disable --now pi-oled.service
sudo rm -f /etc/systemd/system/pi-oled.service
sudo rm -rf /opt/pi-oled-app
sudo systemctl daemon-reload
```
