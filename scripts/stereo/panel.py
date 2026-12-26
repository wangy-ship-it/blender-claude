"""One Bucharest cast panel -> flat relief height map + matching photo tone.

    python -I scripts/stereo/panel.py 010

Straighten one photo of the cast (between the top and bottom of its outline, or between edges
traced by hand in manual.json), then estimate depth from it.
"""
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import binary_fill_holes, gaussian_filter, gaussian_filter1d, label, median_filter, uniform_filter

ROOT = Path(__file__).resolve().parents[2]
NUMBER = sys.argv[1]
OUT = ROOT / f"output/panels/{NUMBER}"
PHOTOS = sorted((ROOT / "reference/bucharest/photos").glob(f"panel_{NUMBER}_?.jpg"))
RADIUS_PER_HEIGHT = 1.45  # column radius over the height of a cast, plinth included
ROWS = 1600             # rows of the straightened cast


def cast_outline(photo):
    """The reference photo and a mask of the cast. GrabCut, seeded with "the cast is in the middle",
    because the walls behind the casts differ in colour from room to room."""
    rgb = np.asarray(Image.open(photo).convert("RGB"))
    s = 900 / max(rgb.shape)
    small = cv2.resize(rgb, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    h, w = small.shape[:2]
    m = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    m[int(h * .12):int(h * .85), int(w * .06):int(w * .94)] = cv2.GC_PR_FGD
    m[int(h * .35):int(h * .62), int(w * .3):int(w * .7)] = cv2.GC_FGD
    m[:4] = cv2.GC_BGD
    cv2.setRNGSeed(0)
    cv2.grabCut(small, m, None, np.zeros((1, 65)), np.zeros((1, 65)), 8, cv2.GC_INIT_WITH_MASK)
    fg = ((m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    parts, _ = label(fg)
    middle = parts[h // 4:3 * h // 4, w // 4:3 * w // 4]
    keep = binary_fill_holes(parts == np.bincount(middle[middle > 0]).argmax())
    full = cv2.resize(keep.astype(np.uint8), (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_NEAREST)
    return rgb, full > 0


def foot_line(colour, start=0.76):
    """Row, per column, of the lowest carved surface: everything under it is mount or plinth."""
    g = cv2.cvtColor(colour, cv2.COLOR_RGB2GRAY).astype(np.float32)
    fine = cv2.GaussianBlur(g, (0, 0), 3)                  # plaster grain is finer than carving
    rough = np.abs(fine - cv2.GaussianBlur(g, (0, 0), 14))
    rough = uniform_filter(np.minimum(rough, 25), (25, 101))
    rows, cols = g.shape
    carved = rough > 0.55 * np.median(rough[int(rows * 0.25):int(rows * 0.65)])
    a, b = int(rows * start), int(rows * 0.975)      # the last rows are the outline itself
    lowest = b - 1 - carved[a:b][::-1].argmax(0)
    lowest = np.where(carved[a:b].any(0), lowest, a).astype(float)
    window = max(cols // 12, 101) | 1
    return gaussian_filter1d(median_filter(lowest, window, mode="nearest"), window / 6) + 14


def estimate(grey):
    """Relief (0..1) guessed from one flattened grey photo, plus fine carving."""
    np.save(OUT / "grey.npy", grey.astype(np.uint8))
    subprocess.run([sys.executable, "-I", str(ROOT / "scripts/stereo/depth.py"), str(OUT / "grey.npy"),
                    str(OUT / "depth.npy")], check=True, capture_output=True)
    g = grey / 255
    return (0.9 * np.load(OUT / "depth.npy")
            + 0.3 * np.clip(gaussian_filter(g, 1.2) - gaussian_filter(g, 12), -0.15, 0.15))


def save(rel, colour):
    grey = cv2.cvtColor(colour, cv2.COLOR_RGB2GRAY).astype(np.float32)
    tone = grey / (gaussian_filter(grey, 160) + 1)
    tone = np.clip((tone / np.median(tone)) ** 1.1, 0.3, 1.45).astype(np.float32)
    np.save(OUT / "rel.npy", np.clip(rel - np.percentile(rel, 4), -0.02, 0.14).astype(np.float32))
    np.save(OUT / "tone.npy", tone)
    Image.fromarray(colour).save(OUT / "flat.jpg", quality=92)


def straighten_between(rgb, x, top, bottom):
    """Flat band ROWS high from the photo, between two edges given per column."""
    height = bottom - top
    # widen the columns that the curve of the drum turns away from the camera
    half = max(RADIUS_PER_HEIGHT * np.median(height), 0.6 * len(x))
    turn = np.clip(np.sqrt(np.clip(1 - ((x - x.mean()) / half) ** 2, 0, 1)), 0.55, 1)
    u = np.concatenate([[0], np.cumsum(np.median(height) / height[1:] / turn[1:])])
    wide = int(u[-1] * ROWS / np.median(height))
    sx = np.interp(np.linspace(0, u[-1], wide), u, x).astype(np.float32)
    v = ((np.arange(ROWS) + 0.5) / ROWS)[:, None]
    map_y = (np.interp(sx, x, top)[None] + v * np.interp(sx, x, height)[None]).astype(np.float32)
    return cv2.remap(rgb, np.tile(sx, (ROWS, 1)), map_y, cv2.INTER_CUBIC)


def single(photo):
    """Straighten between the top and bottom of the cast's outline."""
    traced = json.loads((ROOT / "scripts/stereo/manual.json").read_text()).get(NUMBER)
    if traced:                                       # edges traced by hand
        pieces = []
        for piece in traced:
            source = ROOT / f"reference/bucharest/photos/panel_{NUMBER}_{piece['photo']}.jpg"
            rgb = np.asarray(Image.open(source).convert("RGB"))
            if piece.get("fill_wall"):                   # paint the blue gallery wall as plain stone
                rgb = rgb.copy()
                wall = cv2.dilate((rgb[..., 2].astype(int) - rgb[..., 0] > 18).astype(np.uint8), np.ones((9, 9))) > 0
                rgb[wall] = np.median(rgb[~wall], 0)
            h, w = rgb.shape[:2]
            (tx, ty), (bx, by) = (np.array(piece[k]).T for k in ("top", "bottom"))
            x = np.arange(int(max(tx[0], bx[0]) * w), int(min(tx[-1], bx[-1]) * w))
            pieces.append(straighten_between(rgb, x, np.interp(x / w, tx, ty) * h, np.interp(x / w, bx, by) * h))
        flat = np.concatenate(pieces, 1)
        colour = cv2.resize(flat, (int(flat.shape[1] * 1280 / ROWS), 1280), interpolation=cv2.INTER_AREA)
        grey = cv2.cvtColor(colour, cv2.COLOR_RGB2GRAY).astype(np.float32)
        save(estimate(grey).astype(np.float32) * 0.065, colour)
        print(f"panel {NUMBER}: {colour.shape[1]}x1280, traced by hand")
        return
    rgb, mask = cast_outline(photo)
    tall = mask.sum(0)
    cols = np.where(tall > 0.6 * np.percentile(tall, 90))[0]
    x = np.arange(cols[0], cols[-1] + 1)
    top = np.argmax(mask[:, x], 0).astype(float)
    bottom = (mask.shape[0] - 1 - np.argmax(mask[::-1][:, x], 0)).astype(float)
    smooth = lambda y: gaussian_filter1d(median_filter(y, 101), len(x) / 80)
    flat = straighten_between(rgb, x, smooth(top), smooth(bottom))
    wide = flat.shape[1]

    bottom = foot_line(flat)
    rows = 1280
    width = int(round(wide * rows / np.median(bottom)))
    v = ((np.arange(rows) + 0.5) / rows)[:, None]
    cut_y = cv2.resize((v * bottom[None]).astype(np.float32), (width, rows))
    cut_x = np.tile(np.linspace(0, wide - 1, width, dtype=np.float32), (rows, 1))
    colour = cv2.remap(flat, cut_x, cut_y, cv2.INTER_CUBIC)
    grey = cv2.cvtColor(colour, cv2.COLOR_RGB2GRAY).astype(np.float32)
    save(estimate(grey).astype(np.float32) * 0.065, colour)
    print(f"panel {NUMBER}: {width}x{rows}, one photo")


OUT.mkdir(parents=True, exist_ok=True)
single(PHOTOS[0])
