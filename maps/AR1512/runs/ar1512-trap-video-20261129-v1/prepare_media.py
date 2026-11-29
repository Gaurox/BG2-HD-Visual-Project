"""Prepare the two AR1512 TRAP01 transitions and the scoped stock sound patch."""

from hashlib import file_digest
from functools import lru_cache
import json
from pathlib import Path
import re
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
from bg2lib import load_key, resolve_resource
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA, OBJECT, SCRIPT = "AR1512", "TRAP01", "PPCRUS1.BCS"
WORK = ROOT / ".tmp/ar1512-trap-video-20261129-v1"
MEDIA = RUN / AREA
SOURCES = RUN.parents[1] / "animations/TRAP01/sources"
REFERENCES = SOURCES.parent / "references/ar1512-trap01-minimax-20261129-v4"
SIZE = (1408, 1408)
WORLD_RECT = (1860, 535, 352, 352)
FPS = 24
CLIPS = {"close": ("piege-fermeture", 22), "open": ("piege-ouverture", 39)}
PLATES = {"open": "AR1512-TRAP01-01-start-repos-WED-v4-HD-1408x1408.png",
          "closed": "AR1512-TRAP01-02-end-declenche-WED-v4-HD-1408x1408.png"}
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
    obj = objects + 7 * 26
    if object_count < 8 or wed[obj:obj + 8].rstrip(b"\0") != OBJECT.encode("ascii"):
        raise ValueError("TRAP01 WED index differs")
    first_cell, count = unpack_from("<2H", wed, obj + 10)
    trap_cells = set(unpack_from(f"<{count}H", wed, door_cells + 2 * first_cell))
    tile_count, entry_size, entries, tile_size = unpack_from("<4I", tis, 8)
    if (entry_size, tile_size) != (12, 256) or len(tis) != entries + tile_count * entry_size:
        raise ValueError("Installed TIS has unexpected HD layout")

    files = {p.name: digest(p) for p in (wed_path, tis_path)}

    @lru_cache(None)
    def page(number):
        path = override / f"A1512{number:02d}.PVRZ"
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
            rest = secondary if cell in trap_cells and secondary != 65535 else primary
            at = ((x - tile_x) * tile_size, (y - tile_y) * tile_size)
            plates["open"].alpha_composite(tile(rest), at)
            plates["closed"].alpha_composite(tile(primary), at)
    crop = (left % tile_size, top % tile_size, left % tile_size + SIZE[0], top % tile_size + SIZE[1])
    return {state: image.crop(crop).convert("RGB") for state, image in plates.items()}, files


def make_matte():
    # Both rows and their floor slots. Coordinates are local x1 within the crop.
    outline = [(3, 69), (72, 62), (77, 5), (117, 4), (348, 161),
               (348, 289), (328, 301), (276, 287), (242, 300), (3, 119)]
    mask = Image.new("L", SIZE)
    ImageDraw.Draw(mask).polygon([(x * 4, y * 4) for x, y in outline], fill=255)
    alpha = np.asarray(mask.filter(ImageFilter.GaussianBlur(9)), dtype=np.float32)
    height, width = alpha.shape
    edge_x = np.minimum(np.arange(width), np.arange(width)[::-1])
    edge_y = np.minimum(np.arange(height), np.arange(height)[::-1])
    edge = np.minimum(edge_y[:, None], edge_x[None, :])
    return np.rint(alpha * np.clip((edge - 1) / 12, 0, 1)).astype(np.uint8)


def conform_clip(direction, path, count, plates, matte, temp):
    decoded, conformed = temp / "source.rgb", temp / "conformed.rgb"
    ffmpeg("-i", path, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    expected = count * SIZE[0] * SIZE[1] * 3
    if decoded.stat().st_size != expected:
        raise ValueError(f"Unexpected decoded size: {path}")
    frames = np.memmap(decoded, dtype=np.uint8, mode="r", shape=(count, SIZE[1], SIZE[0], 3))
    first, last = (np.asarray(plates[state], dtype=np.float32) for state in ENDPOINTS[direction])
    fade_in, settled, fade_out = (3, 12, 5) if direction == "close" else (5, 18, 7)
    preview = Image.new("RGB", (6 * 168, 190))
    labels = ImageDraw.Draw(preview)
    checks = [0, count // 5, count // 3, count // 2, 3 * count // 4, count - 1]
    with conformed.open("wb") as stream:
        for i, frame in enumerate(frames):
            scene = first + (frame.astype(np.float32) - first) * smoothstep(i / fade_in)
            scene += (last - scene) * smoothstep((i - settled) / fade_out)
            composed = np.rint(scene).astype(np.uint8)
            if i in checks:
                x = checks.index(i) * 168
                rendered = Image.composite(Image.fromarray(composed), Image.fromarray(last.astype(np.uint8)),
                                           Image.fromarray(matte))
                preview.paste(rendered.resize((168, 168), Image.Resampling.LANCZOS), (x, 0))
                labels.text((x + 4, 170), f"{direction} {i / FPS:.2f}s", fill="white")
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
    ffmpeg("-i", path, "-map", "0:a:0", "-map_metadata", "-1",
           "-af", f"aresample=48000,highpass=f=28,volume=-3dB,apad,atrim=end_sample={samples},"
                   f"afade=t=in:ns=576,afade=t=out:ss={samples - 1200}:ns=1200",
           "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", MEDIA / f"{direction}.wav")


def write_report(sources, installed_map):
    bifs, resources = load_key()
    locator, = [loc for name, kind, loc in resources if name.upper() == "PPCRUS1" and kind == 0x03EF]
    original = WORK / SCRIPT
    original.write_bytes(resolve_resource(bifs, locator)[0])
    action = re.compile(rb'(?m)^AC\r?\n26OB\r?\n(?:(?!^AC\r?$)[^\n]*\n){1,10}'
                        rb'[^\n]*"am1300d" "" AC\r?\n', re.I)
    stock = original.read_bytes()
    patched, count = action.subn(b"", stock)
    if count != 4:
        raise ValueError(f"Expected four stock sound calls, found {count}")
    (RUN / SCRIPT).write_bytes(patched)
    report = {
        "area": AREA, "object": OBJECT, "world_rect_x1": WORLD_RECT, "media_size": SIZE, "fps": FPS,
        "sources": {direction: {"path": path.relative_to(SOURCES).as_posix(),
                                "frames": frames, "sha256": digest(path)}
                    for direction, path, frames in sources},
        "assets": {path.name: digest(path) for path in sorted(MEDIA.iterdir())},
        "script": {"name": SCRIPT, "stock_sha256": digest(original), "sha256": digest(RUN / SCRIPT),
                   "removed_stock_sound_calls": count},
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
