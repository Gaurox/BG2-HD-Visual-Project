"""Prepare opaque P1/P3 idle test plates, without generating mattes."""

from hashlib import file_digest
import io
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
AREA = RUN.parents[1]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path

COUNT, FPS = 56, 24
LAYOUT = {
    1: {"index": 5, "rectangle": [1216, 0, 384, 256], "size": [1536, 1024],
        "reference": "P1.png", "audio": False},
    3: {"index": 7, "rectangle": [3688, 1784, 320, 320], "size": [1280, 1280],
        "reference": "AR2806-parasite-3-START-HD.png", "audio": True},
}


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def validate_wed(wed):
    assert wed[:8] == b"WED V1.3"
    _, total, overlay, _, objects, lookup = struct.unpack_from("<6I", wed, 8)
    w, h = struct.unpack_from("<2H", wed, overlay)
    for number, info in LAYOUT.items():
        index = info["index"]
        assert index < total
        name, closed, start, length = struct.unpack_from("<8sHHH", wed, objects+26*index)
        assert name.rstrip(b"\0") == f"CREAT {number}".encode() and closed == 1
        assert length == {1: 17, 3: 20}[number]
        cells = struct.unpack_from(f"<{length}H", wed, lookup+2*start)
        x, y, width, height = info["rectangle"]
        assert x+width <= w*64 and y+height <= h*64
        assert all(c%w*64 < x+width and (c%w+1)*64 > x and c//w*64 < y+height and (c//w+1)*64 > y
                   for c in cells)


def prepare_one(number, info, out):
    source = AREA / f"animations/CREAT{number}/sources/P{number}"
    clip = source / f"P{number}.mp4"
    meta = json.loads((source / "metadata.json").read_bytes())
    video, = [s for s in meta["streams"] if s["codec_type"] == "video"]
    width, height = info["size"]
    assert (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_frames"])) == (width, height, "24/1", COUNT)
    assert digest(clip) == meta["original_sha256"]
    graph = json.loads((source / "api-prompt.json").read_bytes())
    ref = source / "references" / info["reference"]
    assert {value for n in graph.values() if n["class_type"] == "LoadImage" for value in n["is_changed"]} == {digest(ref)}
    with Image.open(ref) as reference:
        assert reference.size == (width, height)
    out.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory() as temp:
        raw = Path(temp) / "video.rgb"
        ffmpeg("-i", clip, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == width*height*3*COUNT
        with raw.open("rb") as frames, (out / "idle.bc1").open("wb") as stage:
            for _ in range(COUNT):
                image = Image.frombytes("RGB", (width, height), frames.read(width*height*3))
                encoded = io.BytesIO()
                image.save(encoded, format="DDS", pixel_format="DXT1")
                data = encoded.getvalue()
                assert data[84:88] == b"DXT1" and len(data) == 128+width*height//2
                stage.write(data[128:])
        if info["audio"]:
            raw_audio = Path(temp) / "audio.s16"
            ffmpeg("-i", clip, "-map", "0:a:0", "-ac", 1, "-ar", 48000, "-f", "s16le", raw_audio)
            samples = np.fromfile(raw_audio, dtype="<i2").astype(np.float64)
            length = COUNT*48000//FPS
            samples = np.pad(samples[:length], (0, max(0, length-len(samples))))
            samples -= samples.mean()
            ramp = .5-.5*np.cos(np.linspace(0, np.pi, 576))
            samples[:576] *= ramp
            samples[-576:] *= ramp[::-1]
            (out / "idle.pcm").write_bytes(np.rint(np.clip(samples, -32768, 32767)).astype("<i2").tobytes())
    names = ("idle.bc1", "idle.pcm") if info["audio"] else ("idle.bc1",)
    return {"source": clip.relative_to(ROOT).as_posix(), "sha256": digest(clip),
            "reference_sha256": digest(ref), "world_rect_x1": info["rectangle"], "size": info["size"],
            "wed_index": info["index"], "fps": FPS, "frame_count": COUNT,
            "assets": {name: digest(out/name) for name in names}}


def main():
    override = get_path("bg2ee_game_root", required=True) / "override"
    validate_wed((override / "AR2806.WED").read_bytes())
    report = {"area": "AR2806", "kind": "opaque terrain overlay below actors", "parasites": {},
              "map": {f"AR2806.{ext}": digest(override / f"AR2806.{ext}") for ext in ("WED", "TIS")}}
    for n, info in LAYOUT.items():
        name = f"CREAT{n}"
        report["parasites"][name] = prepare_one(n, info, RUN / "runtime" / name)
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
