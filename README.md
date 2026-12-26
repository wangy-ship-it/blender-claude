# Trajan's Column in Blender

A 3D model of Trajan's Column with its whole spiral frieze, built from photographs with Claude Code
and Blender.

<a href="https://github.com/wangy-ship-it/blender-claude/releases/download/v1.0/trajan_vertical_1080x1920.mp4"><img src="docs/preview.gif" alt="Preview of the marble column video" width="320"></a>

[Download the full 60-second video (1080x1920 MP4, 102 MB)](https://github.com/wangy-ship-it/blender-claude/releases/download/v1.0/trajan_vertical_1080x1920.mp4)

## The model

[Download the Blender file](https://github.com/wangy-ship-it/blender-claude/releases/download/v1.0/trajan_column.blend) (1.4 GB, textures included). Made with Blender 5.1. The mesh is
very dense, so expect it to be slow on a computer with little memory. For non-commercial use, as the
relief was estimated with a non-commercially licensed depth model.

## How it works

Photos of plaster casts are straightened into flat panels, a depth model estimates the relief,
the panels are joined into one continuous frieze, and Blender wraps it around the column,
adds a procedural marble surface and renders the video.

The relief depth is a plausible reconstruction, not a measurement, and some joins between casts
are still visible.

## Credits

- Photos of the plaster casts at the National Museum of Romanian History, Bucharest: Joe Mabel and
  Wikimedia Commons contributors, public domain.
- Depth: [Depth Anything V2 Large](https://huggingface.co/depth-anything/Depth-Anything-V2-Large-hf),
  licensed CC-BY-NC-4.0 (non-commercial use only).

This is a personal, non-commercial project.

## Running it

The photos, models and videos are not stored in the repository.

Needs Blender 5.1 and a Python environment in `.venv` with torch, transformers, numpy, scipy,
pillow, opencv-python-headless and imageio-ffmpeg.

Run from this folder, in order (`Blender` = /Applications/Blender.app/Contents/MacOS/Blender):

    .venv/bin/python -I scripts/fetch_bucharest.py              # download the photos
    .venv/bin/python -I scripts/stereo/build_panels.py          # one relief panel per cast
    .venv/bin/python -I scripts/stereo/join.py 1 125            # one continuous frieze
    Blender -b --python scripts/trajan_v5.py                    # stone model (needed by the next step)
    Blender -b output/trajan_v5.blend --python scripts/marble.py          # output/trajan_v6.blend
    Blender -b output/trajan_v6.blend --python scripts/video_vertical.py -- all
    .venv/bin/python -I scripts/encode_vertical.py              # MP4s in output/video_v6

Hand-traced panel edges are in scripts/stereo/manual.json.
The model's textures are in output/column/tone: keep them next to the .blend file.
