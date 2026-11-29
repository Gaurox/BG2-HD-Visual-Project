"""Conform the five AR2900 eye closures to the installed HD WED and TIS."""

from dataclasses import dataclass
from functools import lru_cache
from hashlib import file_digest
import json
from pathlib import Path
import shutil
from struct import unpack_from
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA = "AR2900"
WORK = ROOT / ".tmp/ar2900-eyes-video-20261130-v1"
MEDIA = RUN / AREA
FPS, FRAMES, AUDIO_RATE = 24, 56, 48000
SILENCE_FROM = 2.24
ASSET_NAMES = ("close.mp4", "close.wav", "open.bgra", "closed.bgra", "matte.alpha")


@dataclass(frozen=True)
class Eye:
    number: int
    bounds: tuple[int, int, int, int]
    ellipse: tuple[int, int, int, int]
    finish_from: int
    open_tiles: tuple[int, ...]
    closed_tiles: tuple[int, ...]

    @property
    def name(self):
        return f"EYE{self.number:02d}"

    @property
    def size(self):
        return self.bounds[2] * 4, self.bounds[3] * 4


EYES = (
    Eye(1, (1804, 368, 96, 96), (192, 167, 172, 154), 47, (400, 401), (2991, 2992)),
    Eye(2, (1818, 235, 96, 96), (196, 188, 176, 169), 43, (276, 277), (2980, 2981)),
    Eye(3, (1978, 117, 80, 80), (158, 149, 153, 140), 40, (155,), (2976,)),
    Eye(4, (2123, 255, 80, 80), (158, 163, 153, 151), 44, (281, 282, 343), (2985, 2986, 2990)),
    Eye(5, (2135, 384, 80, 80), (163, 151, 150, 142), 43, (405, 406, 467, 468), (2996, 2997, 2998, 2999)),
)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def smoothstep(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def read_source(eye):
    folder = RUN.parents[1] / "animations" / eye.name
    stem = f"o{eye.number}"
    source = folder / "sources" / stem
    data = json.loads((source / "metadata.json").read_bytes())
    video, = [row for row in data["streams"] if row["codec_type"] == "video"]
    if ((video["width"], video["height"], video["avg_frame_rate"], int(video["nb_frames"]))
            != (384, 384, "24/1", FRAMES) or not any(row["codec_type"] == "audio" for row in data["streams"])):
        raise ValueError(f"Unexpected source format for {eye.name}")
    graph = json.loads((source / "api-prompt.json").read_bytes())
    node, = [row for row in graph.values() if row["class_type"] == "MiniMaxH3ImageToVideo"]
    refs = source / "references"
    refs.mkdir(exist_ok=True)
    for socket, pose in (("first_frame", "01-ouvert"), ("last_frame", "02-pierre")):
        info = graph[node["inputs"][socket][0]]
        width, height = eye.size
        name = f"{AREA}-{eye.name}-{pose}-HD-{width}x{height}.png"
        path = folder / f"references/ar2900-{eye.name.lower()}-minimax-20261130-v1" / name
        if info["inputs"]["image"] != name or digest(path) != info["is_changed"][0]:
            raise ValueError(f"Unexpected {eye.name} source reference: {socket}")
        target = refs / name
        if not target.exists():
            shutil.copy2(path, target)
        if digest(target) != digest(path):
            raise ValueError(f"Archived reference differs: {target}")
    clip = source / f"{stem}.mp4"
    if digest(clip) != data["original_sha256"]:
        raise ValueError(f"Archived clip differs: {clip}")
    return clip


def read_native_plates(override):
    wed_path, tis_path = (override / f"{AREA}.{suffix}" for suffix in ("WED", "TIS"))
    wed, tis = wed_path.read_bytes(), tis_path.read_bytes()
    if wed[:8] != b"WED V1.3" or tis[:8] != b"TIS V1  ":
        raise ValueError("Unsupported installed WED/TIS format")
    _, count, overlay, _, objects, door_cells = unpack_from("<6I", wed, 8)
    cols, rows = unpack_from("<2H", wed, overlay)
    tilemap, lookup = unpack_from("<2I", wed, overlay + 16)
    tile_count, entry_size, entries, tile_size = unpack_from("<4I", tis, 8)
    if (entry_size, tile_size) != (12, 256) or len(tis) != entries + tile_count * entry_size:
        raise ValueError("Expected installed x4 TIS")
    files = {path.name: digest(path) for path in (wed_path, tis_path)}
    cell_tiles = []
    for cell in range(cols * rows):
        first, frames, secondary = unpack_from("<3H", wed, tilemap + cell * 10)
        primary = unpack_from(f"<{frames}H", wed, lookup + first * 2)
        cell_tiles.append((primary, secondary))

    @lru_cache(None)
    def page(number):
        path = override / f"A2900{number:02d}.PVRZ"
        files[path.name] = digest(path)
        return decode_pvrz_page(path.read_bytes())

    @lru_cache(None)
    def tile(index):
        if not 0 <= index < tile_count:
            raise ValueError(f"Invalid TIS index: {index}")
        number, x, y = unpack_from("<3I", tis, entries + entry_size * index)
        if number == 0xFFFFFFFF:
            return Image.new("RGB", (tile_size, tile_size))
        image = page(number)
        if x + tile_size > image.width or y + tile_size > image.height:
            raise ValueError("TIS tile exceeds its page")
        return image.crop((x, y, x + tile_size, y + tile_size)).convert("RGB")

    result = {}
    for eye in EYES:
        obj, = [pos for pos in range(objects, objects + 26 * count, 26)
                if wed[pos:pos+8].rstrip(b"\0") == eye.name.encode("ascii")]
        start, length = unpack_from("<2H", wed, obj + 10)
        cells = set(unpack_from(f"<{length}H", wed, door_cells + 2 * start))
        primary = {index for cell in cells for index in cell_tiles[cell][0]}
        secondary = {cell_tiles[cell][1] for cell in cells}
        other = {index for cell, (indices, alt) in enumerate(cell_tiles) if cell not in cells
                 for index in (*indices, alt)}
        if (tuple(sorted(primary - secondary - other)), tuple(sorted(secondary - primary - other))) != (
                eye.open_tiles, eye.closed_tiles):
            raise ValueError(f"Exclusive WED indices differ for {eye.name}")
        left, top, width, height = (v * 4 for v in eye.bounds)
        right, bottom = left + width, top + height
        if right > cols * tile_size or bottom > rows * tile_size:
            raise ValueError(f"Crop exceeds map for {eye.name}")
        plates = {state: Image.new("RGB", eye.size) for state in ("open", "closed")}
        for y in range(top // tile_size, (bottom - 1) // tile_size + 1):
            for x in range(left // tile_size, (right - 1) // tile_size + 1):
                cell = y * cols + x
                (index,), alternate = cell_tiles[cell]
                tx, ty = x * tile_size, y * tile_size
                region = (max(left, tx), max(top, ty), min(right, tx + tile_size), min(bottom, ty + tile_size))
                box = (region[0]-tx, region[1]-ty, region[2]-tx, region[3]-ty)
                target = (region[0]-left, region[1]-top)
                plates["open"].paste(tile(index).crop(box), target)
                plates["closed"].paste(tile(alternate if cell in cells else index).crop(box), target)
        result[eye.name] = plates
    return result, files


def elliptical_matte(eye):
    width, height = eye.size
    x, y, rx, ry = eye.ellipse
    yy, xx = np.ogrid[:height, :width]
    radius = np.hypot((xx - x) / rx, (yy - y) / ry)
    alpha = np.rint(255 * smoothstep((1 - radius) / 0.32)).astype(np.uint8)
    if any(np.any(edge) for edge in (alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1])):
        raise ValueError(f"Matte touches the rectangle edge for {eye.name}")
    return alpha


def conform(eye, source, plates, matte, temp, target, preview):
    width, height = eye.size
    decoded, conformed = temp / "decoded.rgb", temp / "conformed.rgb"
    ffmpeg("-i", source, "-map", "0:v:0", "-vf", f"scale={width}:{height}:flags=lanczos",
           "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    if decoded.stat().st_size != FRAMES * width * height * 3:
        raise ValueError(f"Unexpected decoded frame count for {eye.name}")
    frames = np.memmap(decoded, dtype=np.uint8, mode="r", shape=(FRAMES, height, width, 3))
    opened, closed = (np.asarray(plates[state], dtype=np.float32) for state in ("open", "closed"))
    matte_img = Image.fromarray(matte)
    samples = (0, 12, 24, 36, 48, 55)
    with conformed.open("wb") as file:
        for i, frame in enumerate(frames):
            scene = opened + (frame - opened) * smoothstep(i / 5)
            scene += (closed - scene) * smoothstep((i - eye.finish_from) / (53 - eye.finish_from))
            rgb = np.rint(scene).astype(np.uint8)
            if i in samples:
                row = (eye.number - 1) * 155
                composed = Image.composite(Image.fromarray(rgb), plates["closed"], matte_img)
                preview.paste(composed.resize((144, 144), Image.Resampling.LANCZOS), (samples.index(i)*144, row))
            file.write(rgb.tobytes())
    del frames
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{width}x{height}", "-framerate", FPS,
           "-i", conformed, "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264",
           "-preset", "fast", "-crf", 16, "-g", 1, "-bf", 0, "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "iec61966-2-1", "-movflags", "+faststart", target / "close.mp4")
    silence, length = round(SILENCE_FROM * AUDIO_RATE), FRAMES * AUDIO_RATE // FPS
    ffmpeg("-i", source, "-map", "0:a:0", "-map_metadata", "-1", "-af",
           f"aresample={AUDIO_RATE},highpass=f=28,volume=-3dB,afade=t=in:d=0.015,"
           f"afade=t=out:st=1.98:d=0.26,atrim=end_sample={silence},apad=whole_len={length}",
           "-ar", AUDIO_RATE, "-ac", 2, "-c:a", "pcm_s16le", target / "close.wav")


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    plates, map_files = read_native_plates(get_path("bg2ee_game_root", required=True) / "override")
    report = {"area": AREA, "fps": FPS, "frames": FRAMES, "pcm_silence_from_s": SILENCE_FROM,
              "render_layer": "ground-before-foreground-objects", "map": map_files, "eyes": {}}
    preview = Image.new("RGB", (864, 155 * len(EYES)))
    labels = ImageDraw.Draw(preview)
    for eye in EYES:
        clip = read_source(eye)
        target = MEDIA / eye.name
        target.mkdir(parents=True, exist_ok=True)
        alpha = elliptical_matte(eye)
        (target / "matte.alpha").write_bytes(alpha.tobytes())
        endpoints = plates[eye.name]
        for pose, plate in endpoints.items():
            (target / f"{pose}.bgra").write_bytes(np.dstack((np.asarray(plate)[:, :, ::-1], alpha)).tobytes())
        with tempfile.TemporaryDirectory(dir=WORK) as temp:
            conform(eye, clip, endpoints, alpha, Path(temp), target, preview)
        labels.text((4, (eye.number - 1) * 155 + 143), eye.name, fill="white")
        report["eyes"][eye.name] = {
            "world_rect_x1": eye.bounds, "media_size": eye.size, "matte_ellipse_px": eye.ellipse,
            "source": {"path": clip.relative_to(ROOT).as_posix(), "sha256": digest(clip)},
            "assets": {name: digest(target / name) for name in ASSET_NAMES},
        }
    preview.save(WORK / "masked-preview.png")
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
