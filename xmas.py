#!/usr/bin/env python3
"""Christmas program for the 11x44 LED badge."""
import argparse
import math
import random

from PIL import Image

from badge import (FRAME_WIDTH, ROWS, WIDTH, Message, add_output_args, hconcat,
                   output, sprite, text_image)

# '#' = always on, 'o' = blinking light (on in even/odd frames by position)
TREE = """
.....#.....
....###....
...#o###...
....###....
..###o###..
.#o#####o#.
...##o##...
.##o###o##.
#####o#####
....###....
....###....
"""

SNOWMAN = """
...#####...
...#####...
.#########.
..#.....#..
..#.#.#.#..
..#.....#..
...#####...
.##.....##.
#....#....#
#....#....#
.#########.
"""

GIFT = """
.##...##.
#..#.#..#
.#..#..#.
#########
#...#...#
#########
#...#...#
#...#...#
#...#...#
#...#...#
#########
"""

FLAKE = """
.....#.....
...#.#.#...
....###....
.#...#...#.
..#..#..#..
###########
..#..#..#..
.#...#...#.
....###....
...#.#.#...
.....#.....
"""

STAR = """
.....#.....
.....#.....
....###....
###########
.#########.
..#######..
...#####...
..###.###..
..##...##..
.##.....##.
.#.......#.
"""


def tree(phase=None):
    """Tree sprite; with phase 0/1, only half of the lights are on."""
    art = TREE
    lights = [i for i, ch in enumerate(art) if ch == "o"]
    chars = list(art)
    for n, i in enumerate(lights):
        chars[i] = "#" if phase is None or n % 2 == phase else "."
    return sprite("".join(chars))


def canvas(parts, gap=2):
    """Center sprites on a full-width frame."""
    row = hconcat(parts, gap)
    out = Image.new("1", (WIDTH, ROWS), 0)
    out.paste(row, ((WIDTH - row.width) // 2, 0))
    return out


def frames(images):
    out = Image.new("1", (FRAME_WIDTH * len(images), ROWS), 0)
    for i, img in enumerate(images):
        out.paste(img, (i * FRAME_WIDTH, 0))
    return out


def snowfall(nframes=22, nflakes=16, seed=24):
    """Snow falling over a tree and a snowman, seamless loop."""
    rnd = random.Random(seed)
    scene = Image.new("1", (WIDTH, ROWS), 0)
    scene.paste(tree(), (3, 0))
    scene.paste(sprite(SNOWMAN), (WIDTH - 14, 0))
    for x in range(WIDTH):
        scene.putpixel((x, ROWS - 1), 1)
    # slow flakes need 2 frames per row: period 2*ROWS == nframes
    flakes = [(rnd.randrange(WIDTH), rnd.randrange(2 * ROWS), rnd.choice((1, 2)))
              for _ in range(nflakes)]
    out = []
    for t in range(nframes):
        img = scene.copy()
        for x0, phase, slowness in flakes:
            y = ((phase + t) // slowness) % ROWS
            x = (x0 + round(math.sin(2 * math.pi * (t + phase) / nframes))) % WIDTH
            if y < ROWS - 1 and not scene.getpixel((x, y)):
                img.putpixel((x, y), 1)
        out.append(img)
    return frames(out)


def twinkle():
    """Tree with alternating lights between gifts and a star."""
    return frames([canvas([sprite(STAR), tree(p), sprite(GIFT)], gap=3)
                   for p in (0, 0, 1, 1)])


def greeting():
    flake = sprite(FLAKE)
    image = hconcat([flake, text_image("Joyeux Noël"), flake], gap=3)
    return Message(image, mode="left", speed=5)


def snow():
    return Message(snowfall(), mode="animation", speed=6)


def twinkling_tree():
    return Message(twinkle(), mode="animation", speed=4)


def christmas_scene():
    image = canvas([tree(), sprite(GIFT), sprite(SNOWMAN)])
    return Message(image, mode="snowflake", speed=5)


# flag -> (message factory, help), in program order
SHOWS = {
    "greeting": (greeting, '"Joyeux Noël" scrolling between two snowflakes'),
    "snow": (snow, "snow falling on a tree and a snowman"),
    "twinkle": (twinkling_tree, "tree with twinkling lights, star and gift"),
    "scene": (christmas_scene, "tree, gift and snowman in snowflake mode"),
}


def main():
    p = argparse.ArgumentParser(
        description=__doc__,
        epilog="Without any show flag, all shows are sent, in the order above.")
    for name, (_, help_text) in SHOWS.items():
        p.add_argument(f"--{name}", action="store_true", help=help_text)
    add_output_args(p, brightness=50)
    a = p.parse_args()
    chosen = [name for name in SHOWS if getattr(a, name)] or list(SHOWS)
    output([SHOWS[name][0]() for name in chosen], a)


if __name__ == "__main__":
    main()
