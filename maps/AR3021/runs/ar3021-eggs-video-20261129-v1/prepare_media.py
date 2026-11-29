"""Conform the AR3021 paired capsule opening to the installed HD map."""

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
from build_graphics_inventory import KeyIndex
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA, OBJECT = "AR3021", "EGG01+EGG02"
SCRIPT = f"{AREA}.BCS"
WORK = ROOT / ".tmp/ar3021-eggs-video-20261129-v1"
MEDIA = RUN / AREA
SOURCES = RUN.parents[1] / "animations/EGG01/sources"
REFERENCES = SOURCES.parents[1] / "EGG01-EGG02/references/ar3021-eggs-minimax-20261129-v1"
SIZE = (2240, 960)
WORLD_RECT = (232, 808, 560, 240)
FPS = 24
FRAMES = 73
CLIP = "MiniMax_H3_00257_"
PLATES = {"closed": "AR3021-EGG01-EGG02-01-ferme-HD-2240x960.png",
          "open": "AR3021-EGG01-EGG02-02-ouvert-HD-2240x960.png"}
OPENING_FADE_END = 8
SETTLED_FRAME = 59
EXACT_OPEN_FRAME = 64
AUDIO_SILENCE_FROM = 2.96
CAPSULE_OUTLINES = (
    ((53, 27), (68, 26), (85, 38), (99, 56), (106, 79), (106, 113), (100, 141),
     (91, 159), (78, 170), (58, 171), (44, 161), (36, 145), (34, 115), (35, 83), (40, 55), (46, 38)),
    ((462, 45), (478, 46), (494, 57), (507, 78), (514, 105), (513, 134), (512, 159),
     (503, 178), (487, 187), (465, 182), (448, 171), (437, 153), (432, 131), (430, 107), (433, 82), (443, 61)),
)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def smoothstep(t):
    t = min(1, max(0, t))
    return t * t * (3 - 2 * t)


def read_source():
    folder = SOURCES / CLIP
    metadata = json.loads((folder / "metadata.json").read_bytes())
    video, = [stream for stream in metadata["streams"] if stream["codec_type"] == "video"]
    if ((video["width"], video["height"]) != SIZE or video["avg_frame_rate"] != "24/1"
            or int(video["nb_frames"]) != FRAMES
            or not any(stream["codec_type"] == "audio" for stream in metadata["streams"])):
        raise ValueError("Unexpected original video or audio streams")
    graph = json.loads((folder / "api-prompt.json").read_bytes())
    node, = [item for item in graph.values() if item["class_type"] == "MiniMaxH3ImageToVideo"]
    references = folder / "references"
    references.mkdir(exist_ok=True)
    for socket, state in (("first_frame", "closed"), ("last_frame", "open")):
        ref = graph[node["inputs"][socket][0]]
        name = PLATES[state]
        source, target = REFERENCES / name, references / name
        expected = ref["is_changed"][0]
        if ref["inputs"]["image"] != name or digest(source) != expected:
            raise ValueError(f"Incorrect {socket} reference")
        if not target.exists():
            shutil.copy2(source, target)
        if digest(target) != expected:
            raise ValueError(f"Reference archive differs: {target}")
    clip = folder / f"{CLIP}.mp4"
    if digest(clip) != metadata["original_sha256"]:
        raise ValueError(f"Original differs: {clip}")
    return clip


def read_native_plates(override):
    """Compose the two endpoints from the active Steam dev WED/TIS/PVRZ."""
    wed_path, tis_path = (override / f"{AREA}.{suffix}" for suffix in ("WED", "TIS"))
    wed, tis = wed_path.read_bytes(), tis_path.read_bytes()
    if wed[:8] != b"WED V1.3" or tis[:8] != b"TIS V1  ":
        raise ValueError("Unsupported installed map format")
    _, object_count, overlay, _, objects, door_cells = unpack_from("<6I", wed, 8)
    width, height = unpack_from("<2H", wed, overlay)
    tilemap, lookup = unpack_from("<2I", wed, overlay + 16)
    capsule_cells = {}
    for i in range(object_count):
        obj = objects + i * 26
        name = wed[obj:obj + 8].rstrip(b"\0")
        if name in (b"EGG01", b"EGG02"):
            state, first_cell, count = unpack_from("<3H", wed, obj + 8)
            if state != 1:
                raise ValueError(f"Expected a closed default state: {name}")
            capsule_cells[name] = set(unpack_from(f"<{count}H", wed, door_cells + 2 * first_cell))
    if set(capsule_cells) != {b"EGG01", b"EGG02"}:
        raise ValueError("Missing paired capsule WED objects")
    active_cells = set.union(*capsule_cells.values())
    # Confirm that the watched EGG01 tile indices cannot be drawn by another object.
    outside, open_indices, closed_indices = set(), set(), set()
    for cell in range(width * height):
        index, frames, alternate = unpack_from("<3H", wed, tilemap + cell * 10)
        primary = set(unpack_from(f"<{frames}H", wed, lookup + index * 2))
        if cell in capsule_cells[b"EGG01"]:
            open_indices.update(primary)
            closed_indices.add(alternate)
        else:
            outside.update(primary | {alternate})
    if (open_indices != {504, 505, 542, 543, 580, 581}
            or closed_indices != {1228, 1229, 1239, 1240, 1250, 1251}
            or (open_indices | closed_indices) & outside):
        raise ValueError("EGG01 tile observer differs from the installed WED")
    tile_count, entry_size, entries, tile_size = unpack_from("<4I", tis, 8)
    if (entry_size, tile_size) != (12, 256) or len(tis) != entries + tile_count * entry_size:
        raise ValueError("Installed TIS has unexpected HD layout")

    files = {p.name: digest(p) for p in (wed_path, tis_path)}

    @lru_cache(None)
    def page(number):
        path = override / f"A3021{number:02d}.PVRZ"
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
            deployed = secondary if cell in active_cells and secondary != 65535 else primary
            at = ((x - tile_x) * tile_size, (y - tile_y) * tile_size)
            plates["open"].alpha_composite(tile(primary), at)
            plates["closed"].alpha_composite(tile(deployed), at)
    crop = (left % tile_size, top % tile_size, left % tile_size + SIZE[0], top % tile_size + SIZE[1])
    return {state: image.crop(crop).convert("RGB") for state, image in plates.items()}, files


def make_matte():
    mask = Image.new("L", SIZE)
    draw = ImageDraw.Draw(mask)
    for outline in CAPSULE_OUTLINES:
        draw.polygon([(x * 4, y * 4) for x, y in outline], fill=255)
    # Feather inward. The matte stays exactly zero outside the two polygons.
    alpha = np.minimum(np.asarray(mask), np.asarray(mask.filter(ImageFilter.GaussianBlur(8))))
    if np.any(alpha[:, 107 * 4:430 * 4]) or np.any(alpha[0]) or np.any(alpha[-1]):
        raise ValueError("Capsule matte covers the space between the capsules or the crop boundary")
    return alpha


def conform_clip(path, plates, matte, temp):
    decoded, conformed = temp / "source.rgb", temp / "conformed.rgb"
    ffmpeg("-i", path, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    if decoded.stat().st_size != FRAMES * SIZE[0] * SIZE[1] * 3:
        raise ValueError("Unexpected decoded video size")
    frames = np.memmap(decoded, dtype=np.uint8, mode="r", shape=(FRAMES, SIZE[1], SIZE[0], 3))
    closed, opened = (np.asarray(plates[state], dtype=np.float32) for state in ("closed", "open"))
    visible = matte != 0
    checks = (0, 12, 24, 36, 48, EXACT_OPEN_FRAME)
    preview = Image.new("RGB", (1120, 3 * 255))
    labels = ImageDraw.Draw(preview)
    with conformed.open("wb") as stream:
        for i, frame in enumerate(frames):
            scene = closed + (frame.astype(np.float32) - closed) * smoothstep(i / OPENING_FADE_END)
            scene += (opened - scene) * smoothstep((i - SETTLED_FRAME) / (EXACT_OPEN_FRAME - SETTLED_FRAME))
            rgb = np.rint(scene).astype(np.uint8)
            if i in checks:
                column, row = checks.index(i) % 2, checks.index(i) // 2
                x, y = column * 560, row * 255
                composite = Image.composite(Image.fromarray(rgb), plates["open"], Image.fromarray(matte))
                preview.paste(composite.resize((560, 240), Image.Resampling.LANCZOS), (x, y))
                labels.text((x + 4, y + 241), f"{i / FPS:.2f}s", fill="white")
            rgb[~visible] = 0
            stream.write(rgb.tobytes())
    del frames
    preview.save(WORK / "open-composite.png")
    Image.fromarray(matte).save(WORK / "matte-preview.png")
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{SIZE[0]}x{SIZE[1]}",
           "-framerate", FPS, "-i", conformed, "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p",
           "-c:v", "libx264", "-threads", 6, "-preset", "fast", "-crf", 16, "-g", 1, "-bf", 0,
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
           "-movflags", "+faststart", MEDIA / "open.mp4")
    silence = round(AUDIO_SILENCE_FROM * 48000)
    samples = FRAMES * 48000 // FPS
    ffmpeg("-i", path, "-map", "0:a:0", "-map_metadata", "-1",
           "-af", f"aresample=48000,highpass=f=28,volume=-3dB,afade=t=in:ns=480,"
                   f"afade=t=out:st=2.76:d=0.20:curve=qsin,atrim=end_sample={silence},apad=whole_len={samples}",
           "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", MEDIA / "open.wav")


def patch_spawn_wait(game):
    index = KeyIndex(game)
    original = index.resolve(index.get(AREA, 1007))
    actions = re.split(rb"(?m)(?=^AC\r?$)", original)
    signature = ((143, b'"Egg01"'), (143, b'"Egg02"'), (272, b'"SPSTRENH"'),
                 (272, b'"SPSTRENH"'), (63, b'1 0 0 0 0"" "" AC'),
                 (7, b'"MindVam"'), (7, b'"MindVam"'))
    def matches(action, opcode, argument):
        return re.match(rb"AC\r?\n" + str(opcode).encode("ascii") + rb"OB\r?\n", action) and argument in action

    (start,) = [i for i in range(len(actions) - len(signature) + 1)
                if all(matches(actions[i + j], *spec) for j, spec in enumerate(signature))]
    wait = start + 4
    actions[wait], count = re.subn(rb'(?m)^1(?= 0 0 0 0"" "" AC\r?$)', b'3', actions[wait])
    if count != 1:
        raise ValueError("Unexpected capsule spawn wait")
    patched = b"".join(actions)
    (RUN / SCRIPT).write_bytes(patched)
    stock = WORK / SCRIPT
    stock.write_bytes(original)
    return {"name": SCRIPT, "stock_sha256": digest(stock), "sha256": digest(RUN / SCRIPT),
            "post_open_wait_s": {"before": 1, "after": 3}}


def main():
    source = read_source()
    WORK.mkdir(parents=True, exist_ok=True)
    MEDIA.mkdir(exist_ok=True)
    game = get_path("bg2ee_game_root", required=True)
    plates, installed_map = read_native_plates(game / "override")
    matte = make_matte()
    (MEDIA / "matte.alpha").write_bytes(matte.tobytes())
    for state, plate in plates.items():
        bgra = np.dstack((np.asarray(plate)[:, :, ::-1], matte))
        (MEDIA / f"{state}.bgra").write_bytes(bgra.tobytes())
    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        conform_clip(source, plates, matte, Path(directory))
    report = {
        "area": AREA, "objects": OBJECT.split("+"), "world_rect_x1": WORLD_RECT, "media_size": SIZE,
        "fps": FPS, "sources": {"open": {"path": source.relative_to(SOURCES).as_posix(), "frames": FRAMES,
                                       "sha256": digest(source)}},
        "assets": {path.name: digest(path) for path in sorted(MEDIA.iterdir())},
        "exact_open_frame": EXACT_OPEN_FRAME, "pcm_silence_from_s": AUDIO_SILENCE_FROM,
        "render_layer": "ground-before-foreground-objects", "script": patch_spawn_wait(game), "map": installed_map,
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
