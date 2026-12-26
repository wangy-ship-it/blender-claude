"""Single-photo depth for a flattened grey panel. Separate process: torch and OpenCV clash.

Uses Depth Anything V2 Large (CC-BY-NC-4.0: non-commercial use only). Depth from a photo is a
plausible reconstruction, not a measurement.
"""
import sys

import numpy as np
import torch
from PIL import Image
from scipy import sparse
from scipy.ndimage import zoom
from scipy.sparse.linalg import spsolve
from transformers import pipeline

device = "mps" if torch.backends.mps.is_available() else "cpu"
model = pipeline("depth-estimation", model="depth-anything/Depth-Anything-V2-Large-hf", device=device)


def run_model(rgb):
    depth = model(Image.fromarray(rgb))["predicted_depth"].squeeze().cpu().numpy()
    return np.array(Image.fromarray(depth).resize((rgb.shape[1], rgb.shape[0]), Image.BICUBIC))


def tiled_depth(rgb):
    """Depth from overlapping tiles for sharper forms. Each tile is only relative,
    so it is scaled and shifted to agree with a whole-panel pass, then feathered."""
    whole = run_model(rgb)
    h, w = whole.shape
    size = min(h * 5 // 8, w)
    starts = lambda n: sorted({*range(0, n - size, size // 2), n - size})
    ramp = np.sin(np.linspace(0, np.pi, size + 2)[1:-1]) ** 2 + 1e-3
    weight = np.outer(ramp, ramp)
    total, norm = np.zeros_like(whole), np.zeros_like(whole)
    for y in starts(h):
        for x in starts(w):
            tile = run_model(rgb[y:y + size, x:x + size])
            ref = whole[y:y + size, x:x + size]
            scale, shift = np.polyfit(tile.ravel(), ref.ravel(), 1)
            total[y:y + size, x:x + size] += (scale * tile + shift) * weight
            norm[y:y + size, x:x + size] += weight
    return 0.5 * total / norm + 0.5 * whole


def stone_floor(depth, step=6, stiffness=60.0, asymmetry=0.04):
    """Asymmetric least squares: a stiff sheet that settles on the background and
    passes under anything raised."""
    small = zoom(depth, 1 / step, order=1)
    h, w = small.shape
    second = lambda n: sparse.diags([1, -2, 1], [0, 1, 2], shape=(n - 2, n))
    dy = sparse.kron(second(h), sparse.identity(w))
    dx = sparse.kron(sparse.identity(h), second(w))
    dxy = sparse.kron(sparse.diags([-1, 1], [0, 1], shape=(h - 1, h)),
                      sparse.diags([-1, 1], [0, 1], shape=(w - 1, w)))
    bend = stiffness * (dx.T @ dx + dy.T @ dy + 2 * dxy.T @ dxy)
    d, weight = small.ravel(), np.ones(small.size)
    for _ in range(15):
        floor = spsolve((sparse.diags(weight) + bend).tocsc(), weight * d)
        weight = np.where(d > floor, asymmetry, 1 - asymmetry)
    floor = floor.reshape(h, w)
    return zoom(floor, (depth.shape[0] / h, depth.shape[1] / w), order=1)


grey = np.load(sys.argv[1])
depth = tiled_depth(np.repeat(grey[..., None], 3, 2))
depth = (depth - depth.min()) / (depth.max() - depth.min())
depth = np.clip(depth - stone_floor(depth, step=10), 0, None)
np.save(sys.argv[2], (np.clip(depth / np.percentile(depth, 98), 0, 1) ** 0.75).astype(np.float32))
