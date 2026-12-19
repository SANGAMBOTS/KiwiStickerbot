"""Render a Telegram animation in a separate process, preserving alpha."""
import gzip
import json
import math
import subprocess
import sys

from rlottie_python import LottieAnimation


def render(source, target, ffmpeg):
    with gzip.open(source, "rb") as stream:
        raw = stream.read(4_194_305)
    if len(raw) > 4_194_304:
        raise ValueError("Animation too large")
    data = json.loads(raw)
    if any("p" in asset or "u" in asset for asset in data.get("assets", [])):
        raise ValueError("External assets are unsupported")
    with LottieAnimation.from_data(raw.decode("utf8")) as animation:
        fps = animation.lottie_animation_get_framerate()
        count = animation.lottie_animation_get_totalframe()
        if not 0 < fps <= 120 or not count:
            raise ValueError("Invalid animation timing")
        frames = min(90, math.ceil(30 * count / fps))
        command = [
            ffmpeg, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba",
            "-s", "512x512", "-r", "30", "-i", "pipe:0",
            "-c:v", "ffv1", "-pix_fmt", "bgra", target,
        ]
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for n in range(frames):
                frame = animation.render_pillow_frame(int(n * fps / 30), width=512, height=512)
                encoder.stdin.write(frame.tobytes())
        if encoder.returncode:
            raise ValueError("Animation encoding failed")


if __name__ == "__main__":
    render(*sys.argv[1:])
