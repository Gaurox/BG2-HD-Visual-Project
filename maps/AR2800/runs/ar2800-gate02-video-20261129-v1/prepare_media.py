"""Conform the Gate02 opening to the active Steam dev terrain."""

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

AREA, OBJECT = "AR2800", "GATE02"
SOURCES = RUN.parents[1] / "animations" / OBJECT / "sources" / "po1"
ORIGINAL = SOURCES / "po1.mp4"
SOURCE = SOURCES / "po1-SeedVR7B-x4.mp4"
OUTPUT = RUN / AREA
X, Y, W, H = 2280, 928, 1920, 2560
FPS, COUNT, SCALE, TILE = 24, 73, 4, 256
WED_INDEX = 3
u = struct.unpack_from


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-n", *map(str, args)], check=True)


def video_info(path, width, height):
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=codec_name,pix_fmt,width,height,avg_frame_rate,nb_read_frames,has_b_frames",
        "-of", "json", str(path),
    ]))["streams"]
    video, = streams
    assert (video["width"], video["height"], video["avg_frame_rate"],
            int(video["nb_read_frames"])) == (width, height, f"{FPS}/1", COUNT)
    return video


def plates(override):
    names = {f"{AREA}.WED", f"{AREA}.TIS"}
    wed = (override / f"{AREA}.WED").read_bytes()
    tis = (override / f"{AREA}.TIS").read_bytes()
    assert wed[:8] == b"WED V1.3" and tis[:8] == b"TIS V1  "
    _, objects, overlay, _, doors, door_indices = u("<6I", wed, 8)
    assert objects > WED_INDEX
    name, _, first, count, primary_polys, secondary_polys = u("<8s5H", wed, doors + WED_INDEX*26)
    assert (name.rstrip(b"\0"), count) == (OBJECT.encode(), 36)
    cells = set(u(f"<{count}H", wed, door_indices + first*2))
    columns, _, tileset = u("<HH8s", wed, overlay)
    assert tileset.rstrip(b"\0") == AREA.encode()
    tilemap, indices = u("<2I", wed, overlay + 16)
    tile_count, record_size, position, side = u("<4I", tis, 8)
    assert (record_size, side) == (12, TILE)
    pages = {}

    def tile(index):
        assert 0 <= index < tile_count
        page, x, y = u("<3I", tis, position + index*record_size)
        assert page != 0xffffffff
        if page not in pages:
            name = f"A2800{page:02}.PVRZ"
            names.add(name)
            pages[page] = decode_pvrz_page((override / name).read_bytes())
        return pages[page].crop((x, y, x + TILE, y + TILE)).convert("RGB")

    closed = Image.new("RGB", (W, H))
    opened = closed.copy()
    pairs = []
    footprint = np.zeros((H, W), dtype=bool)
    for row in range(Y//64, (Y + H//SCALE + 63)//64):
        for col in range(X//64, (X + W//SCALE + 63)//64):
            cell = row*columns + col
            entry, frames, secondary, flags = u("<3HB", wed, tilemap + cell*10)
            assert frames == 1 and flags == 0
            primary, = u("<H", wed, indices + entry*2)
            x, y = SCALE*(col*64-X), SCALE*(row*64-Y)
            base = tile(primary)
            opened.paste(base, (x, y))
            if cell in cells:
                assert secondary not in (primary, 0xffff) and 0 <= x <= W-TILE and 0 <= y <= H-TILE
                pairs.append([primary, secondary])
                footprint[y:y+TILE, x:x+TILE] = True
                closed.paste(tile(secondary), (x, y))
            else:
                closed.paste(base, (x, y))
    assert len(pairs) == len(cells)
    return closed, opened, footprint, pairs, (primary_polys, secondary_polys), {
        name: digest(override / name) for name in sorted(names)
    }


def smooth(value):
    t = np.clip(value, 0, 1)
    return t*t*(3 - 2*t)


def motion_matte(footprint):
    motion = Image.new("1", (W, H))
    draw = ImageDraw.Draw(motion)
    # Coordinates in the x1 crop. Leave the lamp and front face of its column native.
    for polygon in (
        [(17, 124), (140, 61), (189, 114), (243, 184), (275, 280), (264, 429),
         (288, 547), (250, 569), (139, 520), (81, 455), (13, 415), (14, 166)],
        [(385, 227), (422, 201), (465, 245), (465, 371), (433, 415), (401, 515),
         (369, 541), (379, 392), (379, 284)],
    ):
        draw.polygon([(SCALE*x, SCALE*y) for x, y in polygon], fill=1)
    motion = smooth(1 - distance_transform_edt(~np.asarray(motion))/24).astype(np.float32)
    matte = np.uint8(np.rint(255*smooth(1 - distance_transform_edt(~(footprint | (motion > 0)))/16)))
    assert not (matte[0].any() or matte[-1].any() or matte[:, 0].any() or matte[:, -1].any())
    return motion[:, :, None], matte


def main():
    video_info(ORIGINAL, W//SCALE, H//SCALE)
    video_info(SOURCE, W, H)
    override = get_path("bg2ee_game_root", required=True) / "override"
    closed, opened, footprint, pairs, polygons, map_hashes = plates(override)
    motion, matte = motion_matte(footprint)
    start, end = (np.asarray(im, dtype=np.float32) for im in (closed, opened))

    OUTPUT.mkdir()
    (OUTPUT / "matte.alpha").write_bytes(matte.tobytes())
    for name, im in (("closed", closed), ("open", opened)):
        bgra = np.dstack((np.asarray(im)[:, :, ::-1], matte))
        (OUTPUT / f"{name}.bgra").write_bytes(bgra.tobytes())
    # The native Door record has no opening sound for Gate02.
    ffmpeg("-i", ORIGINAL, "-map", "0:a:0", "-ar", 48_000, "-c:a", "pcm_s16le", OUTPUT / "open.wav")

    with TemporaryDirectory(prefix="ar2800-gate02-", dir=ROOT / ".tmp") as temporary:
        raw = Path(temporary) / "source.rgb"
        prepared = Path(temporary) / "prepared.rgb"
        ffmpeg("-i", SOURCE, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == COUNT*W*H*3
        frames = np.memmap(raw, dtype=np.uint8, mode="r", shape=(COUNT, H, W, 3))
        evaluate = motion[:, :, 0] > .9
        assert np.abs(start[evaluate]-frames[0][evaluate]).mean() < np.abs(end[evaluate]-frames[0][evaluate]).mean()
        assert np.abs(end[evaluate]-frames[-1][evaluate]).mean() < np.abs(start[evaluate]-frames[-1][evaluate]).mean()
        first_bias = gaussian_filter(start-frames[0], (18, 18, 0)).clip(-20, 20)
        last_bias = gaussian_filter(end-frames[-1], (18, 18, 0)).clip(-20, 20)
        with prepared.open("wb") as stream:
            for index in range(COUNT):
                phase = float(smooth((index-14)/34))
                plate = start + (end-start)*phase
                bias = first_bias + (last_bias-first_bias)*phase
                amount = motion * float(smooth((index-7)/9)*smooth((COUNT-1-index)/15))
                result = np.uint8(np.rint(np.clip(plate + (frames[index]+bias-plate)*amount, 0, 255)))
                stream.write(result.tobytes())
        del frames
        ffmpeg("-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
               "-framerate", FPS, "-i", prepared, "-an", "-vf", "scale=out_color_matrix=bt709",
               "-c:v", "libx264", "-preset", "fast", "-crf", 16, "-g", 1, "-threads", 6,
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "iec61966-2-1", "-movflags", "+faststart", OUTPUT / "open.mp4")
    profile = video_info(OUTPUT / "open.mp4", W, H)
    assert (profile["codec_name"], profile["pix_fmt"], profile["has_b_frames"]) == ("h264", "yuv420p", 0)
    report = {
        "area": AREA, "object": OBJECT, "wed_index": WED_INDEX,
        "world_rect_x1": [X, Y, W//SCALE, H//SCALE], "media_size": [W, H],
        "fps": FPS, "frames": COUNT, "trigger": 'SUELF13.DLG / OpenDoor("Gate02")',
        "render_order": ["terrain", OBJECT, "sprites"], "native_state": "immediate",
        "direction": "opening", "tile_pairs_open_closed": pairs, "wed_polygons_open_closed": polygons,
        "original": ORIGINAL.relative_to(ROOT).as_posix(), "original_sha256": digest(ORIGINAL),
        "source": SOURCE.relative_to(ROOT).as_posix(), "source_sha256": digest(SOURCE),
        "references": {p.name: digest(p) for p in sorted((SOURCES / "references").glob("*.png"))},
        "audio": "MiniMax AAC decoded to 48 kHz PCM",
        "map": map_hashes,
        "assets": {p.name: digest(p) for p in sorted(OUTPUT.iterdir())},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
