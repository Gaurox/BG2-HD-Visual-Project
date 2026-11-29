"""Prepare the AR2100 shaft transition from the retained MiniMax output."""
from functools import lru_cache
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageChops
from scipy.ndimage import binary_fill_holes, distance_transform_edt, gaussian_filter

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
import bg2lib
from archive_minimax_event import archive
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA = "AR2100"
OBJECT = "TRAP"
WORLD = (3064, 120, 464, 464)
SIDE, COUNT, FPS = 1856, 73, 24
CROP = (32, 160, 1632, 1760)
REFERENCE_NAMES = ("01-puits-ouvert", "02-puits-bouche")
SOURCE = RUN.parents[1] / "animations/TRAP/sources/T1"
unpack = struct.unpack_from


def digest(path):
    with path.open("rb") as data:
        return file_digest(data, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def plates(override):
    wed = (override / "AR2100.WED").read_bytes()
    tis = (override / "AR2100.TIS").read_bytes()
    names = {"AR2100.WED", "AR2100.TIS"}
    assert wed.startswith(b"WED V1.3") and tis.startswith(b"TIS V1  ")
    _, objects, overlay, _, doors, door_cells = unpack("<6I", wed, 8)
    assert objects > 2
    resref, _, first, count = unpack("<8s3H", wed, doors + 2 * 26)
    assert (resref.rstrip(b"\0"), count) == (b"TRAP", 32)
    cells = set(unpack(f"<{count}H", wed, door_cells + first * 2))
    columns, _, tileset = unpack("<HH8s", wed, overlay)
    assert tileset.rstrip(b"\0") == b"AR2100"
    tilemap, indices = unpack("<II", wed, overlay + 16)
    size, stride, records, tile_side = unpack("<4I", tis, 8)
    assert (stride, tile_side) == (12, 256)

    @lru_cache(maxsize=16)
    def page_image(index):
        name = f"A2100{index:02}.PVRZ"
        names.add(name)
        return decode_pvrz_page((override / name).read_bytes())

    def tile(index):
        assert 0 <= index < size
        page, x, y = unpack("<III", tis, records + index * stride)
        if page == 0xFFFFFFFF:
            return Image.new("RGB", (tile_side, tile_side))
        return page_image(page).crop((x, y, x + tile_side, y + tile_side)).convert("RGB")

    x, y, width, height = WORLD
    opened = Image.new("RGB", (SIDE, SIDE))
    closed = opened.copy()
    for row in range(y // 64, (y + height + 63) // 64):
        for column in range(x // 64, (x + width + 63) // 64):
            cell = row * columns + column
            entry, frames, secondary, flags = unpack("<3HB", wed, tilemap + 10 * cell)
            primary, = unpack("<H", wed, indices + 2 * entry)
            if cell in cells:
                assert frames == 1 and flags == 0 and secondary not in (primary, 0xFFFF)
            position = ((column * 64 - x) * 4, (row * 64 - y) * 4)
            opened.paste(tile(primary), position)
            closed.paste(tile(secondary if cell in cells else primary), position)
    return opened, closed, {name: digest(override / name) for name in sorted(names)}


def patch_sealing_script(stock):
    blocks = stock.split(b"CR\n")
    matches = [i for i, block in enumerate(blocks) if b'"Door03"OB' in block and b'"GLOBALEarQ1"' in block]
    if len(matches) != 1:
        raise ValueError("Expected one vanilla shaft-sealing block")
    index, = matches
    block = blocks[index]
    actions = list(re.finditer(rb'(?m)^AC\n(\d+)OB\n.*? AC\n', block, re.S))
    if [int(m[1]) for m in actions] != [116, 169, 26, 254, 202, 63, 144, 203, 63, 269, 177, 254, 263, 173, 173]:
        raise ValueError("Unexpected vanilla sealing action order")
    for pos in reversed((2, 3, 4, 5, 7, 8, 11)):
        action = actions[pos]
        if pos == 8:
            replacement = action[0].replace(b'\n1 0 0 0 0""', b'\n5 0 0 0 0""')
            assert replacement != action[0]
        else:
            replacement = b""
        block = block[:action.start()] + replacement + block[action.end():]
    blocks[index] = block
    return b"CR\n".join(blocks)


def smooth(x):
    t = np.clip(x, 0, 1)
    return t * t * (3 - 2 * t)


def main():
    if (RUN / "media.json").exists():
        raise SystemExit("This production run is already complete")
    source = Path(sys.argv[1]).resolve(strict=True)
    desktop = source.parent
    game = get_path("bg2ee_game_root", required=True)
    start, end, map_hashes = plates(game / "override")
    archive(source, SOURCE.parent)
    references = SOURCE / "references"
    references.mkdir(exist_ok=True)
    for label, plate in zip(REFERENCE_NAMES, (start, end), strict=True):
        name = f"AR2100-TRAP-{label}-HD-1600x1600.png"
        with Image.open(desktop / name) as reference:
            assert reference.size == (1600, 1600)
            assert ImageChops.difference(reference.convert("RGB"), plate.crop(CROP)).getbbox() is None
        shutil.copy2(desktop / name, references / name)

    output = RUN / AREA
    output.mkdir(exist_ok=True)
    source = SOURCE / source.name
    first, last = (np.asarray(plate, dtype=np.float32) for plate in (start, end))
    delta = np.abs(first - last).max(axis=2)
    matte = np.uint8(np.rint(255 * smooth(1 - distance_transform_edt(delta == 0) / 24)))
    (output / "matte.alpha").write_bytes(matte.tobytes())
    for name, rgb in (("open", first), ("closed", last)):
        np.dstack((rgb[:, :, ::-1].astype(np.uint8), matte)).tofile(output / f"{name}.bgra")

    left, top, right, bottom = CROP
    crop = np.s_[top:bottom, left:right]
    ffmpeg("-i", source, "-map", "0:a:0", "-ar", 48_000, "-c:a", "pcm_s16le", output / "close.wav")
    with TemporaryDirectory(prefix="ar2100-trap-", dir=ROOT / ".tmp") as temp:
        raw = Path(temp) / "source.rgb"
        conformed = Path(temp) / "conformed.rgb"
        ffmpeg("-i", source, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == COUNT * 1600 * 1600 * 3
        frames = np.memmap(raw, mode="r", dtype=np.uint8, shape=(COUNT, 1600, 1600, 3))
        meaningful = delta[crop] > 38
        for frame, expect, other in ((frames[0], first, last), (frames[-1], last, first)):
            pixels = frame[meaningful]
            assert np.abs(pixels - expect[crop][meaningful]).mean() < np.abs(pixels - other[crop][meaningful]).mean()
        # Keep the glow around the stairs, feather the clip into the wider native patch,
        # and use native terrain at both endpoints and in the outer margin.
        footprint = binary_fill_holes(gaussian_filter(delta[crop], 4) > 5)
        y, x = np.mgrid[:1600, :1600]
        border = np.minimum.reduce((x, y, 1599-x, 1599-y))
        motion = smooth(1 - distance_transform_edt(~footprint) / 80) * smooth(border / 48)
        join = motion[:, :, None].astype(np.float32)
        with conformed.open("wb") as stream:
            for index, frame in enumerate(frames):
                plate = first + (last - first) * float(smooth((index - 28) / 30))
                weight = join * float(smooth(index / 5) * smooth((COUNT - 1 - index) / 8))
                plate[crop] += (frame - plate[crop]) * weight
                stream.write(np.rint(plate).clip(0, 255).astype(np.uint8).tobytes())
        del frame, frames
        ffmpeg("-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{SIDE}x{SIDE}",
               "-framerate", FPS, "-i", conformed, "-an", "-vf", "scale=out_color_matrix=bt709",
               "-c:v", "libx264", "-preset", "fast", "-crf", 16, "-g", 1, "-threads", 6,
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "iec61966-2-1", "-movflags", "+faststart", output / "close.mp4")

    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_streams",
        "-of", "json", str(output / "close.mp4")]))["streams"]
    video, = streams
    assert (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_read_frames"]),
            video["codec_name"], video["pix_fmt"], video["has_b_frames"]) == (SIDE, SIDE, "24/1", COUNT,
                                                                              "h264", "yuv420p", 0)
    bifs, resources = bg2lib.load_key()
    stock = bg2lib.resolve_resource(bifs, next(loc for name, kind, loc in resources if name == AREA and kind == 1007))[0]
    patch = patch_sealing_script(stock)
    script = RUN / "AR2100.BCS"
    script.write_bytes(patch)
    report = {
        "area": AREA, "object": OBJECT, "wed_index": 2, "world_rect_x1": list(WORLD),
        "source": source.relative_to(ROOT).as_posix(), "source_sha256": digest(source),
        "source_size": [1600, 1600], "source_rect_x1": [3072, 160, 400, 400],
        "runtime_size": [SIDE, SIDE], "fps": FPS, "frames": COUNT,
        "references": {path.name: digest(path) for path in sorted(references.glob("*.png"))},
        "assets": {path.name: digest(path) for path in sorted(output.iterdir())},
        "map": map_hashes,
        "script": {"stock_sha256": sha256(stock).hexdigest(), "sha256": digest(script)},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
