#!/usr/bin/env python3
"""A fox in profile, standing or hunting (mousing leap into the snow)."""
import argparse
import random

from PIL import Image

from badge import (FRAME_WIDTH, MODES, ROWS, WIDTH, Message, add_output_args, hconcat,
                   output, sprite, text_image)

# Sitting fox facing right, full height: pointed ears, snout, bushy tail.
FOX = """
............#..#...
............####...
...........######..
...........#.#####.
............###....
.......#####.##....
.....##########....
...###.########....
.####..########....
####...##.##.##....
.##...###.##.###...
"""

# Small hunting fox sprites, facing right. Bottom row touches the ground.
STAND = """
..........#.#.
..........####
##........###.
.##########...
..#########...
..#.#....#.#..
"""

LISTEN = """
...........#.#
..........####
##........###.
.#########....
..########....
..#.#...#.#...
"""

CROUCH = """
...........#.#
##........####
.###########..
..#########...
.##.#....##.#.
"""

LEAP = """
............#.#
...........####
..........###..
........####...
.....#####.....
...######......
.##.#..........
##.#...........
"""

APEX = """
.....#######....
##############..
#.##.......###..
............###.
.............#.#
"""

DIVE = """
##.......
.##......
..###....
...####..
....####.
.....###.
......###
.......##
"""

# Nose in the snow: only the hind legs and the tail stick out.
BURIED = """
##....
.##...
..##..
..###.
...##.
"""

# Walking stride (alternates with STAND).
STEP = """
..........#.#.
..........####
##........###.
.##########...
..#########...
...#.#..#.#...
"""

GROUND = ROWS - 1  # snow line row


def flip(image):
    return image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)


def standing(text=None, gap=3):
    fox = sprite(FOX)
    return hconcat([fox, text_image(text)], gap=gap) if text else fox


def scene(parts, splash=()):
    """One frame: snow line plus sprites placed by their bottom-left corner."""
    frame = Image.new("1", (WIDTH, ROWS), 0)
    for x in range(WIDTH):
        frame.putpixel((x, GROUND), 1)
    for art, x, bottom in parts:
        img = sprite(art)
        frame.paste(img, (x, bottom - img.height + 1))
    for x, y in splash:
        if 0 <= x < WIDTH and 0 <= y < ROWS:
            frame.putpixel((x, y), 1)
    for x in range(WIDTH):  # the snow line hides what is below the surface
        frame.putpixel((x, GROUND), 1)
    return frame


def splash(cx, spread, seed):
    rnd = random.Random(seed)
    return [(cx + rnd.randint(-spread, spread), GROUND - rnd.randint(1, spread))
            for _ in range(2 * spread)]


def hunt():
    """Mousing sequence: listen, crouch, leap, dive, stay buried, come back."""
    g = GROUND - 1  # bottom row of a fox standing on the snow
    steps = (
        [(STAND, 2, g)] * 3
        + [(LISTEN, 2, g), (STAND, 2, g), (LISTEN, 2, g), (LISTEN, 2, g)]
        + [(CROUCH, 2, g)] * 3
        + [(LEAP, 5, g), (LEAP, 9, 6), (APEX, 14, 4), (APEX, 18, 4),
           (DIVE, 23, 7), (DIVE, 25, 10)]
    )
    frames = [scene([s]) for s in steps]
    frames += [scene([(BURIED, 29, g)], splash(31, s, s)) for s in (4, 3, 2)]
    frames += [scene([(BURIED, 29, g)])] * 4
    frames += [scene([(STAND, 26, g)])] * 3
    # trot back to the start, facing left
    back = [flip(sprite(a)) for a in (STAND, STEP)]
    for i, x in enumerate(range(26, 1, -2)):
        frame = scene([])
        frame.paste(back[i % 2], (x, g - back[0].height + 1))
        frames.append(frame)
    out = Image.new("1", (FRAME_WIDTH * len(frames), ROWS), 0)
    for i, frame in enumerate(frames):
        out.paste(frame, (i * FRAME_WIDTH, 0))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text", nargs="?")
    p.add_argument("--hunt", action="store_true", help="hunting fox animation")
    p.add_argument("-s", "--speed", type=int, default=None, choices=range(1, 9))
    p.add_argument("-m", "--mode", default="fixed", choices=MODES)
    p.add_argument("--flash", action="store_true")
    p.add_argument("--border", action="store_true")
    add_output_args(p, brightness=50)
    a = p.parse_args()
    if a.hunt:
        msg = Message(hunt(), "animation", a.speed or 5, a.flash, a.border)
    else:
        mode = "left" if a.text and a.mode == "fixed" else a.mode
        msg = Message(standing(a.text), mode, a.speed or 4, a.flash, a.border)
    output([msg], a)


if __name__ == "__main__":
    main()
