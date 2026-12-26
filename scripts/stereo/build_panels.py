"""Run panel.py for every panel that has a photo.

    python -I scripts/stereo/build_panels.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
numbers = sorted({m[1] for p in (ROOT / "reference/bucharest/photos").glob("panel_*.jpg")
                  if (m := re.fullmatch(r"panel_(\d{3})_[A-Z]", p.stem))})
for i, n in enumerate(numbers):
    run = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/stereo/panel.py"), n],
                         capture_output=True, text=True, timeout=900)
    print(f"[{i + 1}/{len(numbers)}] {n} {'ok' if run.returncode == 0 else 'FAILED'}", flush=True)
    for name in ("grey.npy", "depth.npy"):
        (ROOT / f"output/panels/{n}/{name}").unlink(missing_ok=True)
