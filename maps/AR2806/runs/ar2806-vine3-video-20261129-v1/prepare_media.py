"""Conform the vanilla FL2VA clip to the installed x4 Tree of Life terrain."""

from hashlib import file_digest
import json
from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREA = "AR2806"
SOURCE = RUN.parents[1] / "animations/VINE3/sources/MiniMax_H3_00180_/MiniMax_H3_00180_.mp4"
SIZE, FPS, COUNT = 1248, 24, 124
X, Y = 48, 1488
OUTPUT = RUN / AREA
u = struct.unpack_from


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def plates():
    override = get_path("bg2ee_game_root", required=True) / "override"
    wed_name, tis_name = f"{AREA}.WED", f"{AREA}.TIS"
    wed, tis = ((override / name).read_bytes() for name in (wed_name, tis_name))
    assert wed[:8] == b"WED V1.3" and tis[:8] == b"TIS V1  "
    tile_count, tile_record, tile_offset, side = u("<4I", tis, 8)
    assert tile_record == 12 and side == 256
    _, objects, off, _, doors, lookup = u("<6I", wed, 8)
    width, height = u("<2H", wed, off)
    assert (width, height) == (65, 43)
    tilemap, indices = u("<2I", wed, off + 16)
    for index in range(objects):
        name, closed, start, count = u("<8shHH", wed, doors + 26 * index)
        if name.rstrip(b"\0") == b"VINE 3":
            break
    else:
        raise ValueError("VINE 3 missing from the installed WED")
    assert closed == 1
    active_cells = set(u(f"<{count}H", wed, lookup + 2 * start))
    names = {wed_name, tis_name}
    pages = {}

    def tile(index):
        assert index < tile_count
        page, x, y = u("<3I", tis, tile_offset + index * tile_record)
        if page == 0xFFFFFFFF:
            return Image.new("RGB", (side, side))
        if page not in pages:
            name = f"A2806{page:02}.PVRZ"
            names.add(name)
            pages[page] = decode_pvrz_page((override / name).read_bytes())
        return pages[page].crop((x, y, x + side, y + side)).convert("RGB")

    start_img = Image.new("RGB", (SIZE * 4, SIZE * 4))
    end_img = start_img.copy()
    footprint = np.zeros((SIZE, SIZE), dtype=bool)
    changed = []
    for row in range(Y // 64, (Y + SIZE + 63) // 64):
        for col in range(X // 64, (X + SIZE + 63) // 64):
            cell = width * row + col
            offset, frames, secondary = u("<3H", wed, tilemap + cell * 10)
            assert frames == 1
            primary = u("<H", wed, indices + offset * 2)[0]
            x, y = col * 64 - X, row * 64 - Y
            image = tile(primary)
            end_img.paste(image, (4 * x, 4 * y))
            if cell in active_cells and secondary not in (0xFFFF, primary):
                assert 0 <= x <= SIZE - 64 and 0 <= y <= SIZE - 64
                footprint[y:y+64, x:x+64] = True
                changed.append((primary, secondary))
                image = tile(secondary)
            start_img.paste(image, (4 * x, 4 * y))
    assert len(changed) == 120
    return (
        [np.asarray(image.resize((SIZE, SIZE), Image.Resampling.BOX), dtype=np.float32)
         for image in (start_img, end_img)],
        footprint,
        {name: digest(override / name) for name in sorted(names)},
        changed,
    )


def composite():
    (start, end), footprint, map_hashes, changed = plates()
    OUTPUT.mkdir(exist_ok=True)
    # Cover the entire switched WED footprint during the camera pan.
    exterior = distance_transform_edt(~footprint)
    matte = np.uint8(np.rint(255 * smooth(1 - exterior / 14)))
    assert not (matte[0].any() or matte[-1].any() or matte[:, 0].any() or matte[:, -1].any())
    (OUTPUT / "matte.alpha").write_bytes(matte.tobytes())
    for label, img in (("closed", start), ("open", end)):
        bgra = np.dstack((img[:, :, ::-1].astype(np.uint8), matte))
        (OUTPUT / f"{label}.bgra").write_bytes(bgra.tobytes())

    # The moving coils occupy a diagonal band in the selected clip. Keep the
    # registered HD backdrop elsewhere, even inside the endpoint hold matte.
    sweep = Image.new("1", (SIZE, SIZE))
    ImageDraw.Draw(sweep).polygon([
        (78, 115), (185, 65), (295, 115), (405, 235), (525, 366), (655, 515),
        (815, 650), (955, 795), (1110, 905), (1155, 1035), (1055, 1155),
        (770, 1170), (615, 1115), (535, 920), (410, 755), (285, 620),
        (179, 485), (110, 345), (74, 190),
    ], fill=1)
    motion = smooth(1 - distance_transform_edt(~np.asarray(sweep)) / 65).astype(np.float32)
    with TemporaryDirectory(prefix="ar2806-vine3-", dir=ROOT / ".tmp") as temp:
        raw = Path(temp) / "source.rgb"
        composed = Path(temp) / "conformed.rgb"
        ffmpeg("-i", SOURCE, "-map", "0:v:0", "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == COUNT * SIZE**2 * 3
        frames = np.memmap(raw, dtype=np.uint8, mode="r", shape=(COUNT, SIZE, SIZE, 3))
        corrections = [gaussian_filter(plate - frame.astype(np.float32), (20, 20, 0)).clip(-18, 18)
                       for plate, frame in ((start, frames[0]), (end, frames[-1]))]
        preview = Image.new("RGB", (1248, 624))
        sample = (0, 17, 34, 51, 68, 85, 102, 123)
        with composed.open("wb") as output:
            for index, frame in enumerate(frames):
                if index in (0, COUNT - 1):
                    result = (start if index == 0 else end).astype(np.uint8)
                else:
                    phase = smooth((index - 14) / 85)
                    fixed = start + (end - start) * phase
                    bias = corrections[0] * (1 - phase) + corrections[1] * phase
                    fade = smooth(index / 8) * smooth((COUNT - 1 - index) / 12)
                    weight = (motion * fade)[:, :, None]
                    result = np.uint8(np.rint(np.clip(fixed + (frame + bias - fixed) * weight, 0, 255)))
                if index in sample:
                    slot = sample.index(index)
                    preview.paste(Image.fromarray(result).resize((312, 312), Image.Resampling.LANCZOS),
                                  (312 * (slot % 4), 312 * (slot // 4)))
                result[matte == 0] = 0
                output.write(result.tobytes())
        del frame, frames
        preview.save(RUN / "apercu.jpg", quality=91)
        ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", f"{SIZE}x{SIZE}",
               "-framerate", FPS, "-i", composed, "-an", "-c:v", "libx264",
               "-preset", "fast", "-crf", 15, "-g", 1, "-threads", 6, "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", OUTPUT / "open.mp4")
    ffmpeg("-i", SOURCE, "-map", "0:a:0", "-vn", "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le",
           OUTPUT / "open.wav")
    report = {
        "area": AREA, "object": "VINE 3", "world_rect": [X, Y, SIZE, SIZE],
        "media_size": [SIZE, SIZE], "terrain_size_x4_nearest": [SIZE * 4, SIZE * 4],
        "fps": FPS, "frames": COUNT, "source_sha256": digest(SOURCE),
        "assets": {p.name: digest(p) for p in sorted(OUTPUT.iterdir())},
        "map": map_hashes, "tile_pairs": changed,
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    composite()
