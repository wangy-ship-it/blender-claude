"""Vertical 4K frames -> 2160x3840 master and a 1080x1920 copy."""
import subprocess
from pathlib import Path
import imageio_ffmpeg

out = Path(__file__).resolve().parent.parent / "output/video_v6"
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
h264 = ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
master = out / "trajan_vertical_4k.mp4"
subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", "24", "-i", str(out / "frames/f_%04d.png"),
                *h264, str(master)], check=True)
subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", str(master), "-vf", "scale=1080:1920:flags=lanczos",
                *h264, str(out / "trajan_vertical_1080x1920.mp4")], check=True)
print("encoded")
