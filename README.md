# led-badge

Scripts to drive a USB 11×44 LED name badge (WCH CH583 chip, USB ID `0416:5020`) from Linux, without the vendor software.

The scripts write directly to the `/dev/hidraw*` device node: no USB/HID library is required.

## Requirements

- Linux with `udev` and `systemd-logind` (for user access, see below).
- Python 3 and [Pillow](https://python-pillow.org/) (`python-pillow` on Arch).
- The Terminus bitmap font (`terminus-font` on Arch), used to render text: `/usr/share/fonts/misc/ter-u12b.otb`.

## Device access

By default, the badge's `/dev/hidraw*` node is owned by `root` with mode `0600`. The `udev/70-led-badge.rules` rule grants access to the user logged in on the local seat (`uaccess` tag):

```sh
sudo cp udev/70-led-badge.rules /etc/udev/rules.d/
sudo udevadm control --reload
sudo udevadm trigger --action=add --attr-match=idVendor=0416
```

Unplug and replug the badge if needed. To check:

```sh
getfacl /dev/hidraw0   # should contain a user:<you>:rw- line
```

> The file prefix matters: `uaccess` only takes effect if the rule is processed **before** `73-seat-late.rules`. Named `99-<something>`, the file would set the mode but not the user ACL.

The badge is found automatically by its USB ID, whatever its `hidraw` number.

## Usage

### Common options and slots

The badge holds up to 8 messages (slots), played one after another in a loop.

All scripts accept these options:

| Option | Values | Default | Effect |
|---|---|---|---|
| `--slot` | 1 to 8 | none | First slot to write, the other slots are kept |
| `-b`, `--brightness` | 100, 75, 50, 25 | 100 (`badge.py`), 50 (others) | Brightness (%), global to the badge |
| `-d`, `--device` | path | auto | Force the `/dev/hidrawN` device |
| `--preview` | | | Print the images in the terminal, send nothing |

The badge cannot update a single slot: every upload rewrites all 8. The scripts therefore keep a copy of the last uploaded program in `~/.local/state/led-badge/slots.json` (`$XDG_STATE_HOME` if set):

- without `--slot`, the whole badge is replaced by the new message(s) and the copy is reset
- with `--slot N`, the message(s) go to slot N (then N+1, when a script sends several) and the other slots are rewritten from the copy.

```sh
./xmas.py --snow                 # badge = snow only
./stork.py "Bienvenue" --slot 2  # slot 1 = snow, slot 2 = storks
./fox.py --hunt --slot 3         # slots 1-2 kept, slot 3 = fox
```

### Plain text: `badge.py`

```sh
./badge.py "Hello"
./badge.py "Coffee?" -m fixed --border
./badge.py "Warning" -m laser -s 6 --flash -b 25
```

| Option | Values | Default | Effect |
|---|---|---|---|
| `-m`, `--mode` | `left`, `right`, `up`, `down`, `fixed`, `animation`, `snowflake`, `picture`, `laser` | `left` | Display effect |
| `-s`, `--speed` | 1 to 8 | 4 | Speed |
| `--flash` | | | Blink |
| `--border` | | | Animated border |

Plus the [common options](#common-options-and-slots).

### Christmas program: `xmas.py`

```sh
./xmas.py                      # all four shows (50% brightness)
./xmas.py --snow               # snow only
./xmas.py --greeting --twinkle # two shows, in program order
./xmas.py --scene --slot 5     # scene in slot 5, other slots kept
./xmas.py --preview            # preview in the terminal, nothing sent
```

One flag per show, without any flag, all four are sent. Selected shows always go in this order, to consecutive slots (from `--slot`, or from slot 1):

| Flag | Show |
|---|---|
| `--greeting` | "Joyeux Noël" scrolling between two snowflakes |
| `--snow` | snow falling on a tree and a snowman (animation) |
| `--twinkle` | tree with twinkling lights, between a star and a gift (animation) |
| `--scene` | tree, gift and snowman in `snowflake` mode |

The drawings are ASCII art at the top of `xmas.py` (`#` = LED on, `o` = blinking light): edit them in place.

### Text between two storks: `stork.py`

```sh
./stork.py "Bienvenue"              # scroll left (50% brightness)
./stork.py "Hi" -m fixed            # static, if it fits in 44 columns
./stork.py "Bienvenue" --fly        # flying storks animation
./stork.py "Bienvenue" --preview    # preview in the terminal, nothing sent
```

By default, shows the text between two standing storks in profile, facing each other.
With `--fly`, both storks fly from right to left with flapping wings, the text between them (`animation` mode, 2 columns per frame; default
speed 7).

Accepts the same options as `badge.py`, including `--slot` (default brightness: 50%).
The drawings are ASCII art in `stork.py`: `STORK` (standing), `FLIGHT_BODY` and `WINGS` (flight, one wing position per frame).


### Fox: `fox.py`

```sh
./fox.py                    # sitting fox, static
./fox.py "Bonjour"          # sitting fox followed by a scrolling text
./fox.py --hunt             # hunting fox animation
./fox.py --hunt --preview   # preview in the terminal, nothing sent
```

With `--hunt`, the fox goes mousing on a snow line

Accepts the same options as `badge.py`, including `--slot` (default brightness: 50%).
The drawings are ASCII art in `fox.py`: `FOX` (sitting, full height) and the small hunting poses `STAND`, `STEP`, `LISTEN`, `CROUCH`, `LEAP`, `APEX`, `DIVE`, `BURIED`.

## Writing your own messages

`badge.py` can also be used as a library:

```python
from badge import Message, send, sprite, text_image, hconcat

heart = sprite("""
.##.##.
#######
#######
.#####.
..###..
...#...
""")
send([
    Message(hconcat([heart, text_image("Hello"), heart], gap=2), mode="left"),
    Message(text_image("Bye"), mode="fixed", flash=True),
])
send([Message(heart, mode="fixed")], slot=3)  # slot 3 only, others kept
```

- Up to 8 messages per upload, played one after another in a loop.
- `sprite()` builds an image from ASCII art, `text_image()` from text, `hconcat()` places images side by side, vertically centered.
- `send()` without `slot` replaces the whole content of the badge with `slot`, see [slots](#common-options-and-slots).
- For a script of your own, `add_output_args(parser)` and `output(messages, args)` provide the common options (`--slot`, `-b`, `-d`, `--preview`).

## Protocol notes

- Data is sent as 64-byte HID reports, each prefixed with a `0x00` report number byte.
- 64-byte header: `wang` signature, brightness, flash and border masks (one bit per message), speed and mode per message (high nibble: speed − 1, low nibble: mode), length of each message in 8-column blocks (16-bit big endian), date and time.
- Bitmap: for each 8-column block, 11 bytes (one per row, most significant bit on the left). The whole payload is zero-padded to a multiple of 64 bytes.
- Visible area: columns 0 to 43 (`WIDTH = 44`). In `animation` mode, the badge splits the bitmap into 48-column frames (`FRAME_WIDTH = 48`), whose last 4 columns are not displayed.
