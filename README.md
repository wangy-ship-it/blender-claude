# Trajan's Column in Blender

Personal project. Depth comes from Depth Anything V2 Large (CC-BY-NC-4.0, non-commercial use only)
and is a plausible reconstruction, not a measurement. Photos: Wikimedia Commons plaster casts in Bucharest.

Run from this folder, in order (`Blender` = /Applications/Blender.app/Contents/MacOS/Blender):

    .venv/bin/python -I scripts/fetch_bucharest.py              # photos (already downloaded)
    .venv/bin/python -I scripts/stereo/build_panels.py          # one relief panel per cast
    .venv/bin/python -I scripts/stereo/join.py 1 125            # one continuous frieze
    Blender -b --python scripts/trajan_v5.py                    # stone model (needed by the next step)
    Blender -b output/trajan_v5.blend --python scripts/marble.py          # output/trajan_v6.blend
    Blender -b output/trajan_v6.blend --python scripts/video_vertical.py -- all
    .venv/bin/python -I scripts/encode_vertical.py              # MP4s in output/video_v6

Hand-traced panel edges are in scripts/stereo/manual.json.
The model's textures are in output/column/tone: keep them next to the .blend file.
