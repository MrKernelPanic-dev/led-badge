#!/usr/bin/env python3
"""Send messages to a 11x44 LED name badge (USB 0416:5020) via hidraw."""
import argparse
import datetime
import glob
import json
import os
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

ROWS = 11
WIDTH = 44  # visible columns
FRAME_WIDTH = 48  # animation frame stride in the bitmap (6 blocks)
FONT = "/usr/share/fonts/misc/ter-u12b.otb"
MODES = {"left": 0, "right": 1, "up": 2, "down": 3, "fixed": 4,
         "animation": 5, "snowflake": 6, "picture": 7, "laser": 8}
BRIGHTNESS = {100: 0x00, 75: 0x10, 50: 0x20, 25: 0x40}
MAX_MESSAGES = 8
STATE_FILE = os.path.join(
    os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"),
    "led-badge", "slots.json")


@dataclass
class Message:
    image: Image.Image  # mode "1", height ROWS
    mode: str = "left"
    speed: int = 4  # 1..8
    flash: bool = False
    border: bool = False


def find_device():
    for path in glob.glob("/sys/class/hidraw/hidraw*/device/uevent"):
        with open(path) as f:
            if "HID_ID=0003:00000416:00005020" in f.read():
                return "/dev/" + path.split("/")[4]
    raise SystemExit("LED badge not found")


def text_image(text):
    font = ImageFont.truetype(FONT, 12)
    width = max(1, int(font.getlength(text)))
    img = Image.new("1", (width, 16), 0)
    ImageDraw.Draw(img).text((0, 0), text, font=font, fill=1)
    box = img.getbbox() or (0, 0, 1, ROWS)
    top = max(0, min(box[1], box[3] - ROWS))
    return img.crop((0, top, width, top + ROWS))


def sprite(art):
    """Build an image from rows of '#' (on) and any other char (off)."""
    rows = [r for r in art.strip("\n").splitlines()]
    img = Image.new("1", (max(map(len, rows)), len(rows)), 0)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == "#":
                img.putpixel((x, y), 1)
    return img


def hconcat(images, gap=0):
    width = sum(i.width for i in images) + gap * (len(images) - 1)
    out = Image.new("1", (width, ROWS), 0)
    x = 0
    for img in images:
        out.paste(img, (x, (ROWS - img.height) // 2))
        x += img.width + gap
    return out


def pack(image):
    """Return (length in 8-column blocks, bitmap bytes)."""
    cols = (image.width + 7) // 8
    data = bytearray()
    for c in range(cols):
        for y in range(ROWS):
            byte = 0
            for b in range(8):
                x = c * 8 + b
                if x < image.width and image.getpixel((x, y)):
                    byte |= 0x80 >> b
            data.append(byte)
    return cols, bytes(data)


def encode(msg):
    """Serializable slot entry for a message."""
    cols, data = pack(msg.image)
    return {"mode": msg.mode, "speed": msg.speed, "flash": msg.flash,
            "border": msg.border, "cols": cols, "data": data.hex()}


def build(slots, brightness=100):
    """Payload for MAX_MESSAGES slots; empty slots are None."""
    if len(slots) != MAX_MESSAGES or not any(slots):
        raise ValueError(f"{MAX_MESSAGES} slots expected, at least one used")
    header = bytearray(64)
    header[0:5] = b"wang\x00"
    header[5] = BRIGHTNESS[brightness]
    bitmap = b""
    for i, slot in enumerate(slots):
        if not slot:
            continue
        header[6] |= slot["flash"] << i
        header[7] |= slot["border"] << i
        header[8 + i] = ((slot["speed"] - 1) << 4) | MODES[slot["mode"]]
        header[16 + 2 * i:18 + 2 * i] = slot["cols"].to_bytes(2, "big")
        bitmap += bytes.fromhex(slot["data"])
    now = datetime.datetime.now()
    header[38:44] = bytes([now.year % 100, now.month, now.day,
                           now.hour, now.minute, now.second])
    payload = bytes(header) + bitmap
    return payload + bytes(-len(payload) % 64)


def load_slots():
    try:
        with open(STATE_FILE) as f:
            slots = json.load(f)["slots"]
    except (OSError, ValueError, KeyError):
        return [None] * MAX_MESSAGES
    return (slots + [None] * MAX_MESSAGES)[:MAX_MESSAGES]


def save_slots(slots, brightness):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w") as f:
        json.dump({"brightness": brightness, "slots": slots}, f)


def send(messages, brightness=100, device=None, slot=None):
    """Upload messages. Without slot, the whole badge is replaced; with slot
    (1-based), messages go to consecutive slots from there and the other slots
    keep their last known content (the badge always rewrites all 8 slots)."""
    first = (slot or 1) - 1
    if first + len(messages) > MAX_MESSAGES:
        raise SystemExit(f"{len(messages)} message(s) from slot {first + 1} "
                         f"exceed the {MAX_MESSAGES} slots")
    slots = load_slots() if slot else [None] * MAX_MESSAGES
    for i, msg in enumerate(messages):
        slots[first + i] = encode(msg)
    payload = build(slots, brightness)
    fd = os.open(device or find_device(), os.O_WRONLY)
    try:
        for i in range(0, len(payload), 64):
            os.write(fd, b"\x00" + payload[i:i + 64])
    finally:
        os.close(fd)
    save_slots(slots, brightness)


def add_output_args(parser, brightness=100):
    """Options shared by all scripts: brightness, device, slot, preview."""
    parser.add_argument("-b", "--brightness", type=int, default=brightness,
                        choices=BRIGHTNESS)
    parser.add_argument("-d", "--device")
    parser.add_argument("--slot", type=int, choices=range(1, MAX_MESSAGES + 1),
                        help="first slot to write, keeping the others "
                             "(default: replace the whole badge)")
    parser.add_argument("--preview", action="store_true",
                        help="print the images, do not send")


def output(messages, args):
    """Preview or send messages according to add_output_args options."""
    if args.preview:
        for i, msg in enumerate(messages):
            print(f"--- slot {(args.slot or 1) + i}: {msg.mode}")
            preview(msg.image)
        return
    send(messages, args.brightness, args.device, args.slot)


def preview(image):
    for y in range(image.height):
        print("".join("#" if image.getpixel((x, y)) else "." for x in range(image.width)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text")
    p.add_argument("-s", "--speed", type=int, default=4, choices=range(1, 9))
    p.add_argument("-m", "--mode", default="left", choices=MODES)
    p.add_argument("--flash", action="store_true")
    p.add_argument("--border", action="store_true")
    add_output_args(p)
    a = p.parse_args()
    output([Message(text_image(a.text), a.mode, a.speed, a.flash, a.border)], a)


if __name__ == "__main__":
    main()
