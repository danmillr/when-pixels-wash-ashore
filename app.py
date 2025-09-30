#!/usr/bin/env python3
# OLED satellite passes display (SSD1306 128x64) 3-line layout
# Works with the bundle's systemd service and .env config.

import os
import time
import csv
import random
from datetime import datetime
from board import SCL, SDA
import busio
from PIL import Image, ImageDraw, ImageFont
import adafruit_ssd1306

# --------------------
# Config (from .env)
# --------------------
WIDTH  = int(os.getenv("WIDTH", "128"))
HEIGHT = int(os.getenv("HEIGHT", "64"))
I2C_ADDR = int(os.getenv("I2C_ADDR", "0x3C"), 16)

CSV_PATH = os.getenv("CSV_PATH", "/opt/pi-oled-app/data/tuvalu_satellite_passes.csv")

# UI / cadence
PAGE_DURATION       = float(os.getenv("PAGE_DURATION", "3"))     # seconds for static pages
SCROLL_SPEED        = float(os.getenv("SCROLL_SPEED", "0.1"))    # seconds per 2px scroll step
TRANSITION_DURATION = float(os.getenv("TRANSITION_DURATION", "1.5"))

# Font
FONT_PATH = os.getenv("FONT_PATH", "ABCFavoritMonoEdu-Regular.ttf")
FONT_SIZE = int(os.getenv("FONT_SIZE", "14"))

# --------------------
# Display init
# --------------------
i2c = busio.I2C(SCL, SDA)
oled = adafruit_ssd1306.SSD1306_I2C(WIDTH, HEIGHT, i2c, addr=I2C_ADDR)
oled.fill(0)
oled.show()

# Font load (fallback to default if not found)
try:
    font = ImageFont.truetype(FONT_PATH, FONT_SIZE)
except Exception:
    font = ImageFont.load_default()

# --------------------
# Helpers
# --------------------
def display_transition_screen(duration=TRANSITION_DURATION):
    image = Image.new("1", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, HEIGHT), outline=0, fill=0)
    draw.text((0, HEIGHT // 2 - 8), "///////", font=font, fill=255)
    oled.image(image)
    oled.show()
    time.sleep(duration)

def parse_utc(dt_str):
    # CSV format assumed: 'YYYY-MM-DDTHH:MM:SSZ'
    return datetime.strptime(dt_str, '%Y-%m-%dT%H:%M:%SZ')

def load_next_per_atoll(path, now_utc=None):
    """Pick the closest future pass PER atoll (one record per atoll)."""
    now_utc = now_utc or datetime.utcnow()
    future = []
    try:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    dt = parse_utc(row['Date_Time'])
                except Exception:
                    continue
                if dt >= now_utc:
                    future.append((row['Atoll'], dt, row))
    except Exception:
        return []

    future.sort(key=lambda t: t[1])  # time ascending
    picked, seen = [], set()
    for atoll, dt, row in future:
        if atoll not in seen:
            seen.add(atoll)
            picked.append(row)
    return picked

def record_to_lines(row):
    """Return (sticky_header, detail_lines[]) for one record."""
    atoll = row['Atoll']
    dt = parse_utc(row['Date_Time'])
    header = f"Atoll: {atoll}"
    details = [
        f"Date/Time: {dt.strftime('%Y-%m-%d %H:%MZ')}",
        f"Altitude: {row['Altitude (deg)']}",
        f"Azimuth: {row['Azimuth (deg)']}",
        f"Distance: {row['Distance (km)']}",
        f"Velocity: {row['Velocity (km/s)']}",
    ]
    return header, details

def text_width(draw, text):
    return draw.textsize(text, font=font)[0]

def draw_page(image, header, pair, offsets=None):
    """Three-line layout: sticky header (y=0) + two detail lines (y=16, y=32)."""
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, WIDTH, HEIGHT), outline=0, fill=0)

    # Header (sticky)
    draw.text((0, 0), header, font=font, fill=255)

    # Two detail lines
    y_positions = [16, 32]
    for i, ln in enumerate(pair[:2]):
        if not ln:
            continue
        off = 0 if offsets is None else offsets.get(i, 0)
        draw.text((-off, y_positions[i]), ln, font=font, fill=255)

def display_record_with_sticky_header(header, details):
    """Show one record: header fixed; details shown two lines at a time, with scrolling if needed."""
    image = Image.new("1", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)

    # Split details into pages of two lines each (beneath the header)
    pages = [details[i:i+2] for i in range(0, len(details), 2)]

    for pair in pages:
        widths = [text_width(draw, t) if t else 0 for t in pair]
        needs_scroll = [w > WIDTH for w in widths]

        if any(needs_scroll):
            max_offsets = [max(0, w - WIDTH) for w in widths]
            max_scroll = max(max_offsets)
            # Scroll in 2px steps (like your original)
            for step in range(0, max_scroll + 1, 2):
                offsets = {
                    0: min(step, max_offsets[0]) if len(max_offsets) > 0 else 0,
                    1: min(step, max_offsets[1]) if len(max_offsets) > 1 else 0
                }
                draw_page(image, header, pair, offsets=offsets)
                oled.image(image)
                oled.show()
                time.sleep(SCROLL_SPEED)
        else:
            draw_page(image, header, pair, offsets=None)
            oled.image(image)
            oled.show()
            time.sleep(PAGE_DURATION)

# --------------------
# Main loop
# --------------------
def main():
    # Initial selection (closest future pass per atoll)
    records = load_next_per_atoll(CSV_PATH, now_utc=datetime.utcnow())

    # If nothing to show, display a brief message and retry later
    if not records:
        image = Image.new("1", (WIDTH, HEIGHT))
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, WIDTH, HEIGHT), outline=0, fill=0)
        draw.text((0, 0), "No upcoming passes", font=font, fill=255)
        draw.text((0, 16), "Check CSV/time", font=font, fill=255)
        oled.image(image)
        oled.show()
        time.sleep(5)
        records = load_next_per_atoll(CSV_PATH, now_utc=datetime.utcnow())

    # Prepare formatted records
    prepared = [record_to_lines(r) for r in records]

    while True:
        for header, details in prepared:
            display_record_with_sticky_header(header, details)
            display_transition_screen(TRANSITION_DURATION)

        # Refresh selection after cycling through all atolls
        records = load_next_per_atoll(CSV_PATH, now_utc=datetime.utcnow())
        prepared = [record_to_lines(r) for r in records] if records else prepared

if __name__ == "__main__":
    main()
