"""Prepare Adalon2 and the CUT44C override for Steam dev."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt


RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
import bg2lib
from workspace_paths import get_path

SIZE, FPS, COUNT = 1344, 24, 124
SCRIPT = "CUT44C.BCS"
MEDIA = "open.mp4", "open.wav", "matte.alpha", "closed.bgra", "open.bgra"
ACTION = re.compile(rb"(?m)^AC\n(\d+)OB\n.*? AC\n", re.S)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def original_script():
    override = get_path("bg2ee_game_root", required=True) / "override" / SCRIPT
    if override.is_file():
        return override.read_bytes(), digest(override)
    bifs, resources = bg2lib.load_key()
    locator, = (locator for name, kind, locator in resources if name.upper() == "CUT44C" and kind == 1007)
    resource, _ = bg2lib.resolve_resource(bifs, locator)
    return resource, None


def patch_script(source):
    data = source.replace(b"\r\n", b"\n")
    acts = list(ACTION.finditer(data))

    def fields(action):
        return int(action[1]), action[0].splitlines()[-1].split(b'"')[1]

    expected = ([(272, b"SPSTRENH")] * 4 + [(272, b"SPPORTAL")] * 8 +
                [(63, b""), (146, b""), (179, b""), (63, b"")] +
                [(272, b"SHACID2")] * 8 + [(63, b"")])
    if ([fields(a) for a in acts[:25]] != expected or
            b"100AC\n127OB\n" not in data[:acts[0].start()] or
            b'"udsilver"OB\n' not in acts[13][0] or b'24849 0 0 0 0' not in acts[13][0]):
        raise ValueError("Unexpected CUT44C transformation sequence")

    wait = acts[12][0]
    wait_five = wait.replace(b'\n1 0 0 0 0""', b'\n5 0 0 0 0""')
    if wait == wait_five:
        raise ValueError("Missing native wait duration")

    def cue(state):
        return (wait.replace(b"\n63OB\n", b"\n30OB\n")
                .replace(b'\n1 0 0 0 0""', f'\n{state} 0 0 0 0"AR2102HDADALON"'.encode("ascii")))

    return (data[:acts[0].start()] + cue(1) + wait + acts[13][0] + acts[14][0] +
            wait_five + cue(0) + data[acts[24].end():])


def make_matte():
    # Footprint across the full sequence, measured on the 256px contact sheet.
    footprint = Image.new("1", (256, 256))
    ImageDraw.Draw(footprint).polygon(
        [(23, 0), (89, 0), (118, 37), (184, 48), (210, 78), (200, 125),
         (181, 202), (137, 213), (109, 246), (83, 242), (53, 211),
         (24, 175), (28, 118), (40, 82), (16, 42)], fill=1)
    distance = distance_transform_edt(~np.asarray(footprint))
    y, x = np.indices((256, 256))
    edge = np.minimum.reduce([x, y, 255 - x, 255 - y])
    ramp = np.clip(1 - distance / 16, 0, 1) * np.clip(edge / 3, 0, 1)
    return Image.fromarray(np.uint8(np.rint(255 * ramp))).resize((SIZE, SIZE), Image.Resampling.BILINEAR)


def encode(source, start, end, target):
    ffmpeg = ["ffmpeg", "-v", "error", "-nostdin", "-y"]
    decoder = ffmpeg + ["-i", str(source), "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]
    encoder = ffmpeg + [
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE}x{SIZE}", "-r", str(FPS), "-i", "-",
        "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
        "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "23", "-refs", "3", "-g", "24",
        "-sc_threshold", "0", "-bf", "0", "-threads", "6", "-movflags", "+faststart", str(target / "open.mp4"),
    ]
    endpoints = [np.asarray(image.convert("RGB"), dtype=np.float32) for image in (start, end)]
    frame_bytes = SIZE * SIZE * 3
    with subprocess.Popen(decoder, stdout=subprocess.PIPE) as decoded, subprocess.Popen(
            encoder, stdin=subprocess.PIPE) as encoded:
        try:
            for index in range(COUNT):
                frame = decoded.stdout.read(frame_bytes)
                if len(frame) != frame_bytes:
                    raise ValueError(f"Adalon2 ends before frame {index}")
                distance = min(index, COUNT - 1 - index)
                if distance < 6:
                    endpoint = endpoints[0 if index < 6 else 1]
                    frame = np.frombuffer(frame, dtype=np.uint8).reshape((SIZE, SIZE, 3))
                    t = distance / 6
                    frame = np.uint8(np.rint(endpoint + (frame - endpoint) * t)).tobytes()
                encoded.stdin.write(frame)
            if decoded.stdout.read(1):
                raise ValueError(f"Expected exactly {COUNT} frames")
        finally:
            encoded.stdin.close()
            decoded.stdout.close()
        if decoded.wait() or encoded.wait():
            raise RuntimeError("Adalon2 video conversion failed")
    subprocess.run(ffmpeg + ["-i", str(source), "-map", "0:a:0", "-c:a", "pcm_s16le", "-ar", "48000",
                            "-ac", "2", str(target / "open.wav")], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clip", type=Path)
    parser.add_argument("references", type=Path)
    args = parser.parse_args()
    probe = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                                "-show_streams", "-of", "json", args.clip]))["streams"][0]
    if (probe["width"], probe["height"], probe["avg_frame_rate"], int(probe["nb_frames"])) != (SIZE, SIZE, "24/1", COUNT):
        raise ValueError("Unexpected Adalon2 dimensions, frame count or frame rate")
    start, end = [Image.open(args.references / f"{name}-sans-brouillard.png").convert("RGBA")
                  for name in ("START", "END")]
    if start.size != (SIZE, SIZE) or end.size != (SIZE, SIZE):
        raise ValueError("Unexpected endpoint dimensions")

    source, override_hash = original_script()
    (RUN / SCRIPT).write_bytes(patch_script(source))
    target = RUN / "AR2102"
    target.mkdir(exist_ok=True)
    matte = make_matte()
    (target / "matte.alpha").write_bytes(matte.tobytes())
    for image, name in [(start, "closed.bgra"), (end, "open.bgra")]:
        image.putalpha(matte)
        (target / name).write_bytes(image.tobytes("raw", "BGRA"))
    encode(args.clip, start, end, target)
    report = {
        "source": {"name": args.clip.name, "sha256": digest(args.clip)},
        "area": "AR2102", "creature": "UDSILVER", "trigger": "CUT44C / AR2102 HDADALON",
        "world_rect_x1": [1278.72, 1143.31, SIZE * .426018, SIZE * .426018],
        "pixels": [SIZE, SIZE], "fps": FPS, "frames": COUNT,
        "script": {"name": SCRIPT, "override_before": override_hash, "sha256": digest(RUN / SCRIPT)},
        "assets": {name: digest(target / name) for name in MEDIA},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
