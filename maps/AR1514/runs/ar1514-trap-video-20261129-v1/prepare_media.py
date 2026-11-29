"""Prepare the AR1514 TRAP01 clips with the installed HD map endpoints."""

from hashlib import file_digest
from functools import lru_cache
import json
from pathlib import Path
import shutil
from struct import unpack_from
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA, OBJECT = "AR1514", "TRAP01"
WORK = ROOT / ".tmp/ar1514-trap-video-20261129-v1"
MEDIA = RUN / AREA
SOURCES = RUN.parents[1] / "animations/TRAP01/sources"
REFERENCES = SOURCES.parent / "references/ar1514-trap01-minimax-20261129-v2"
SIZE = (1408, 1056)
WORLD_RECT = (432, 1148, 352, 264)
FPS = 24
CLIPS = {"close": ("P1", 22), "open": ("p2", 39)}
PLATES = {"open": "AR1514-TRAP01-01-repos-HD-1408x1056.png",
          "closed": "AR1514-TRAP01-02-declenche-HD-1408x1056.png"}
VIDEO_TIMING = {"close": (3, 10, 4), "open": (3, 21, 5)}
AUDIO_TAIL = {"close": (0.71, 0.83), "open": (1.34, 1.54)}
ENDPOINTS = {"close": ("open", "closed"), "open": ("closed", "open")}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def smoothstep(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def read_sources():
    for direction, (stem, count) in CLIPS.items():
        folder = SOURCES / stem
        metadata = json.loads((folder / "metadata.json").read_bytes())
        video, = [stream for stream in metadata["streams"] if stream["codec_type"] == "video"]
        if ((video["width"], video["height"]) != SIZE or video["avg_frame_rate"] != "24/1"
                or int(video["nb_frames"]) != count
                or not any(stream["codec_type"] == "audio" for stream in metadata["streams"])):
            raise ValueError(f"Unexpected streams for {stem}")
        graph = json.loads((folder / "api-prompt.json").read_bytes())
        node, = [item for item in graph.values() if item["class_type"] == "MiniMaxH3ImageToVideo"]
        references = folder / "references"
        references.mkdir(exist_ok=True)
        for socket, state in zip(("first_frame", "last_frame"), ENDPOINTS[direction], strict=True):
            ref = graph[node["inputs"][socket][0]]
            name = PLATES[state]
            source = REFERENCES / name
            expected = ref["is_changed"][0]
            if ref["inputs"]["image"] != name or digest(source) != expected:
                raise ValueError(f"Incorrect {direction} {socket} reference")
            target = references / name
            if not target.exists():
                shutil.copy2(source, target)
            if digest(target) != expected:
                raise ValueError(f"Reference archive differs: {target}")
        clip = folder / f"{stem}.mp4"
        if digest(clip) != metadata["original_sha256"]:
            raise ValueError(f"Original differs: {clip}")
        yield direction, clip, count


def read_native_plates(override):
    """Compose the two endpoints from the active Steam dev WED/TIS/PVRZ."""
    wed_path, tis_path = (override / f"{AREA}.{suffix}" for suffix in ("WED", "TIS"))
    wed, tis = wed_path.read_bytes(), tis_path.read_bytes()
    if wed[:8] != b"WED V1.3" or tis[:8] != b"TIS V1  ":
        raise ValueError("Unsupported installed map format")
    _, object_count, overlay, _, objects, door_cells = unpack_from("<6I", wed, 8)
    width, height = unpack_from("<2H", wed, overlay)
    tilemap, lookup = unpack_from("<2I", wed, overlay + 16)
    obj = objects + 14 * 26
    if object_count < 15 or wed[obj:obj + 8].rstrip(b"\0") != OBJECT.encode("ascii"):
        raise ValueError("TRAP01 WED index differs")
    first_cell, count = unpack_from("<2H", wed, obj + 10)
    trap_cells = set(unpack_from(f"<{count}H", wed, door_cells + 2 * first_cell))
    tile_count, entry_size, entries, tile_size = unpack_from("<4I", tis, 8)
    if (entry_size, tile_size) != (12, 256) or len(tis) != entries + tile_count * entry_size:
        raise ValueError("Installed TIS has unexpected HD layout")

    files = {p.name: digest(p) for p in (wed_path, tis_path)}

    @lru_cache(None)
    def page(number):
        path = override / f"A1514{number:02d}.PVRZ"
        files[path.name] = digest(path)
        return decode_pvrz_page(path.read_bytes())

    @lru_cache(None)
    def tile(i):
        if not 0 <= i < tile_count:
            raise ValueError(f"Invalid installed TIS index {i}")
        number, x, y = unpack_from("<3I", tis, entries + i * entry_size)
        if number == 0xFFFFFFFF:
            return Image.new("RGBA", (tile_size, tile_size), (0, 0, 0, 255))
        image = page(number)
        if x + tile_size > image.width or y + tile_size > image.height:
            raise ValueError("Installed PVRZ cell exceeds page")
        return image.crop((x, y, x + tile_size, y + tile_size))

    left, top = (n * 4 for n in WORLD_RECT[:2])
    tile_x, tile_y = left // tile_size, top // tile_size
    right = (left + SIZE[0] + tile_size - 1) // tile_size
    bottom = (top + SIZE[1] + tile_size - 1) // tile_size
    if right > width or bottom > height:
        raise ValueError("Reference crop exceeds the installed WED grid")
    canvas_size = ((right - tile_x) * tile_size, (bottom - tile_y) * tile_size)
    plates = {state: Image.new("RGBA", canvas_size, (0, 0, 0, 255)) for state in PLATES}
    for y in range(tile_y, bottom):
        for x in range(tile_x, right):
            cell = y * width + x
            index, frames, secondary = unpack_from("<3H", wed, tilemap + cell * 10)
            if frames != 1:
                raise ValueError(f"Unexpected WED tile cycle at {x}, {y}")
            primary, = unpack_from("<H", wed, lookup + index * 2)
            deployed = secondary if cell in trap_cells and secondary != 65535 else primary
            at = ((x - tile_x) * tile_size, (y - tile_y) * tile_size)
            plates["open"].alpha_composite(tile(primary), at)
            plates["closed"].alpha_composite(tile(deployed), at)
    crop = (left % tile_size, top % tile_size, left % tile_size + SIZE[0], top % tile_size + SIZE[1])
    return {state: image.crop(crop).convert("RGB") for state, image in plates.items()}, files


def make_matte():
    # Use the native x1 differences to avoid baking unrelated HD tile variation into the matte.
    left, top, width, height = WORLD_RECT
    rendus = RUN.parents[1] / "rendus-x1"
    plates = []
    for layer in ("principales", "secondaires"):
        name = f"tuiles-{layer}"
        with Image.open(rendus / name / f"{AREA}-{name}-x1.png") as image:
            plates.append(np.asarray(image.crop((left, top, left + width, top + height)).convert("RGB"),
                                     dtype=np.int16))
    delta = np.max(np.abs(plates[0] - plates[1]), axis=2)
    mask = Image.fromarray(np.where(delta > 10, 255, 0).astype(np.uint8))
    mask = mask.filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(2))
    alpha = np.asarray(mask.resize(SIZE, Image.Resampling.BILINEAR), dtype=np.float32)
    edge_x = np.minimum(np.arange(SIZE[0]), np.arange(SIZE[0])[::-1])
    edge_y = np.minimum(np.arange(SIZE[1]), np.arange(SIZE[1])[::-1])
    edge = np.minimum(edge_y[:, None], edge_x[None, :])
    return np.rint(alpha * np.clip((edge - 1) / 10, 0, 1)).astype(np.uint8)


def conform_clip(direction, path, count, plates, matte, temp):
    decoded, conformed = temp / "source.rgb", temp / "conformed.rgb"
    ffmpeg("-i", path, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    expected = count * SIZE[0] * SIZE[1] * 3
    if decoded.stat().st_size != expected:
        raise ValueError(f"Unexpected decoded size: {path}")
    frames = np.memmap(decoded, dtype=np.uint8, mode="r", shape=(count, SIZE[1], SIZE[0], 3))
    first, last = (np.asarray(plates[state], dtype=np.float32) for state in ENDPOINTS[direction])
    fade_in, settled, fade_out = VIDEO_TIMING[direction]
    preview = Image.new("RGB", (6 * 192, 164))
    labels = ImageDraw.Draw(preview)
    checks = [0, count // 5, count // 3, count // 2, 3 * count // 4, count - 1]
    with conformed.open("wb") as stream:
        for i, frame in enumerate(frames):
            scene = first + (frame.astype(np.float32) - first) * smoothstep(i / fade_in)
            scene += (last - scene) * smoothstep((i - settled) / fade_out)
            composed = np.rint(scene).astype(np.uint8)
            if i in checks:
                x = checks.index(i) * 192
                rendered = Image.composite(Image.fromarray(composed), Image.fromarray(last.astype(np.uint8)),
                                           Image.fromarray(matte))
                preview.paste(rendered.resize((192, 144), Image.Resampling.LANCZOS), (x, 0))
                labels.text((x + 4, 147), f"{direction} {i / FPS:.2f}s", fill="white")
            composed[matte == 0] = 0
            stream.write(composed.tobytes())
    del frames
    preview.save(WORK / f"{direction}-apercu.png")
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{SIZE[0]}x{SIZE[1]}",
           "-framerate", FPS, "-i", conformed, "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p",
           "-c:v", "libx264", "-threads", 6, "-preset", "fast", "-crf", 16, "-g", 1, "-bf", 0,
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
           "-movflags", "+faststart", MEDIA / f"{direction}.mp4")
    samples = count * 48000 // FPS
    fade_start, silent_from = (round(seconds * 48000) for seconds in AUDIO_TAIL[direction])
    ffmpeg("-i", path, "-map", "0:a:0", "-map_metadata", "-1",
           "-af", f"aresample=48000,highpass=f=28,volume=-3dB,afade=t=in:ns=480,"
                   f"afade=t=out:ss={fade_start}:ns={silent_from - fade_start}:curve=qsin,"
                   f"atrim=end_sample={silent_from},apad=whole_len={samples}",
           "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", MEDIA / f"{direction}.wav")


def write_report(sources, installed_map):
    report = {
        "area": AREA, "object": OBJECT, "world_rect_x1": WORLD_RECT, "media_size": SIZE, "fps": FPS,
        "sources": {direction: {"path": path.relative_to(SOURCES).as_posix(),
                                "frames": frames, "sha256": digest(path)}
                    for direction, path, frames in sources},
        "assets": {path.name: digest(path) for path in sorted(MEDIA.iterdir())},
        "pcm_silence_from_s": {direction: timing[1] for direction, timing in AUDIO_TAIL.items()},
        "map": installed_map,
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    sources = list(read_sources())
    WORK.mkdir(parents=True, exist_ok=True)
    MEDIA.mkdir(exist_ok=True)
    plates, installed_map = read_native_plates(get_path("bg2ee_game_root") / "override")
    matte = make_matte()
    (MEDIA / "matte.alpha").write_bytes(matte.tobytes())
    for state, plate in plates.items():
        bgra = np.dstack((np.asarray(plate)[:, :, ::-1], matte))
        (MEDIA / f"{state}.bgra").write_bytes(bgra.tobytes())
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        for direction, path, count in sources:
            conform_clip(direction, path, count, plates, matte, Path(directory))
    write_report(sources, installed_map)


if __name__ == "__main__":
    main()
