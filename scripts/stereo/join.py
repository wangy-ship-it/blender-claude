"""Join flattened panels end to end, cutting out what neighbouring casts repeat.

    python -I scripts/stereo/join.py 1 14
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
first, last = int(sys.argv[1]), int(sys.argv[2])
H = 1280                  # rows of a full band (26.6 m / 23 turns)
FADE = 40
# the frieze opens as a low wedge that grows to full height
OPENING = (0.45, 4)     # starting height, and the panel by whose end it is full


def load(n):
    d = ROOT / f"output/panels/{n:03d}"
    rel, tone = np.load(d / "rel.npy"), np.load(d / "tone.npy")
    return rel.astype(np.float32), tone.astype(np.float32)


Q = 0.25                  # matching is done at quarter size
# joins read by eye, where the search is wrong: {left panel: (x in left, x in right) in pixels}
CUTS = {}


def shapes(tone):
    t = cv2.resize(tone, None, fx=Q, fy=Q, interpolation=cv2.INTER_AREA)
    d = t - cv2.GaussianBlur(t, (0, 0), 8)
    return d / np.sqrt(cv2.GaussianBlur(d * d, (0, 0), 16) + 1e-4)


def overlap(a, b):
    """Slide patches from the left of b over the right of a; accept if they agree on one offset."""
    a, b = shapes(a), shapes(b)
    rows = a.shape[0]
    a0 = max(0, a.shape[1] - 700)
    hits = []
    for x in range(0, min(b.shape[1] - 120, 500), 40):
        best = (0.0,)
        for s in (0.85, 0.9, 0.95, 1.0, 1.05, 1.11, 1.18):
            patch = cv2.resize(b[50:rows - 50, x:x + 120], None, fx=s, fy=s)
            if patch.shape[0] > rows or patch.shape[1] > a.shape[1] - a0:
                continue
            _, v, _, p = cv2.minMaxLoc(cv2.matchTemplate(a[:, a0:], patch, cv2.TM_CCOEFF_NORMED))
            if v > best[0]:
                best = (float(v), s, a0 + p[0] - s * x)         # where b's left edge falls in a
        if best[0]:
            hits.append(best)
    if not hits:
        return None
    score, scale, offset = max(hits)
    agree = [h for h in hits if abs(h[2] - offset) < 45]
    if score < 0.19 or len(agree) < 3:
        return None
    offset = float(np.median([h[2] for h in agree]))
    xa = (max(offset, 0) + a.shape[1]) / 2                      # cut mid-way through the repeat
    xb = (xa - offset) / scale
    if not 0 < xb < b.shape[1]:
        return None
    return int(xa / Q), int(xb / Q), score, len(agree)


numbers = range(first, last + 1)
panels = {n: load(n) for n in numbers}
starts = {n: 0 for n in numbers}
ends = {n: panels[n][0].shape[1] for n in numbers}
report, repeats = [], []
for n in list(numbers)[:-1]:
    found = CUTS[n] + (1.0, 0) if n in CUTS else overlap(panels[n][1], panels[n + 1][1])
    if found and found[0] > starts[n] + 200:
        xa, xb, score, count = found
        dropped = (ends[n] - xa + xb)
        ends[n], starts[n + 1] = min(xa, ends[n]), xb
        repeats.append((n, xa, xb, score))
        report.append(f"{n:03d}|{n + 1:03d}: repeat found (score {score:.2f}, {count} agree, {dropped} px removed)")
    else:
        # broken edges of the casts: trim a little and butt them together
        ends[n] -= 25
        starts[n + 1] = 25
        report.append(f"{n:03d}|{n + 1:03d}: no repeat found, butted")

w = np.linspace(0, 1, 2 * FADE, dtype=np.float32)
parts, held, marks, total = [], None, {}, 0
for n in numbers:
    piece = [a[:, starts[n]:ends[n]] for a in panels[n]]
    if held is not None:
        blend = [np.concatenate([l[:, -FADE:], l[:, -FADE:][:, ::-1]], 1) * (1 - w)
                 + np.concatenate([r[:, :FADE][:, ::-1], r[:, :FADE]], 1) * w for l, r in zip(held, piece)]
        done = [l[:, :-FADE] for l in held]
        parts += [done, blend]
        total += done[0].shape[1] + blend[0].shape[1]
        piece = [r[:, FADE:] for r in piece]
    held = piece
    marks[n] = total + piece[0].shape[1]
parts.append(held)
rel, tone = (np.concatenate([p[i] for p in parts], 1).astype(np.float32) for i in (0, 1))
del parts, held, panels

if first == 1:
    # shrink both ways by the same factor, standing on the ground line, so figures keep their shape
    full = marks.get(OPENING[1], rel.shape[1])
    k = np.interp(np.arange(full), [0, full], [OPENING[0], 1.0]).astype(np.float32)
    new = np.concatenate([[0], np.cumsum(k)])
    out_w = int(new[-1])
    old = np.interp(np.arange(out_w) + 0.5, new, np.arange(full + 1)).astype(np.float32)
    at = np.interp(old, np.arange(full), k).astype(np.float32)
    ys = np.arange(H, dtype=np.float32)[:, None]
    map_y = H - (H - ys) / at[None, :]
    # fade the casts' own top edge into the plain stone above the wedge
    soft = np.clip((ys - H * (1 - at[None, :])) / (70 * at[None, :]), 0, 1).astype(np.float32)

    def warp(a, blank):
        head = []
        for i in range(0, out_w, 4096):
            mx = np.tile(old[i:i + 4096], (H, 1))
            x0, x1 = int(mx.min()), min(int(mx.max()) + 2, full)
            head.append(cv2.remap(a[:, x0:x1], mx - x0, map_y[:, i:i + 4096], cv2.INTER_LINEAR,
                                  borderValue=blank))
        return np.concatenate([blank + (np.concatenate(head, 1) - blank) * soft, a[:, full:]], 1)

    rel, tone = warp(rel, 0.0), warp(tone, 1.0)
    cut = full - out_w
    marks = {n: int(new[m]) if m <= full else m - cut for n, m in marks.items()}
out = ROOT / "output/column"
out.mkdir(exist_ok=True)
np.save(out / "rel.npy", rel)
np.save(out / "tone.npy", tone)
(out / "marks.json").write_text(json.dumps(marks))
view = (np.clip(tone / 1.5, 0, 1) * 255).astype(np.uint8)
step = 32000
for i, x in enumerate(range(0, view.shape[1], step)):
    part = view[:, x:x + step]
    Image.fromarray(part).resize((part.shape[1] // 4, H // 4)).save(out / f"strip_{i:02d}.jpg")
(out / "repeats.json").write_text(json.dumps(repeats))
print("\n".join(report))
print(f"panels {first}-{last}: {rel.shape[1]} px = {rel.shape[1] / H * 26.6 / 23:.1f} m")
