"""Conform Carston's glass transition to the installed Steam dev terrain."""

from hashlib import file_digest
import json
from pathlib import Path
import shutil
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

AREA = "AR3017"
OBJECT = "GLASS01"
ORIGINAL = RUN.parents[1] / "animations/GLASS01"
SOURCE = ORIGINAL / "sources/V1/V1.mp4"
OUTPUT = RUN / AREA
SIZE, FPS, COUNT = 1024, 24, 73
X, Y = 3168, 1952
TILE = 256
u = struct.unpack_from


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def video_info(video):
    stream, = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
        "-show_entries", "stream=codec_name,pix_fmt,width,height,avg_frame_rate,nb_read_frames,has_b_frames",
        "-of", "json", str(video),
    ]))["streams"]
    assert (stream["width"], stream["height"], stream["avg_frame_rate"],
            int(stream["nb_read_frames"])) == (SIZE, SIZE, f"{FPS}/1", COUNT)
    return stream


def plates(override):
    names = {f"{AREA}.WED", f"{AREA}.TIS"}
    wed = (override / f"{AREA}.WED").read_bytes()
    tis = (override / f"{AREA}.TIS").read_bytes()
    assert wed[:8] == b"WED V1.3" and tis[:8] == b"TIS V1  "
    _, objects, overlay, _, doors, lookup = u("<6I", wed, 8)
    assert objects > 6
    name, initial, first, count, primary_polygons, secondary_polygons = u("<8s5H", wed, doors+6*26)
    assert (name.rstrip(b"\0"), initial, count, primary_polygons, secondary_polygons) == (
        b"GLASS01", 1, 9, 1, 0
    )
    cells = set(u(f"<{count}H", wed, lookup + first*2))
    columns, _, tileset = u("<HH8s", wed, overlay)
    assert tileset.rstrip(b"\0") == AREA.encode()
    tilemap, indices = u("<2I", wed, overlay+16)
    tile_count, record_size, position, side = u("<4I", tis, 8)
    assert (record_size, side) == (12, TILE)
    pages = {}

    def tile(index):
        assert index < tile_count
        page, x, y = u("<3I", tis, position + index*record_size)
        assert page != 0xFFFFFFFF
        if page not in pages:
            name = f"A3017{page:02}.PVRZ"
            names.add(name)
            pages[page] = decode_pvrz_page((override / name).read_bytes())
        return pages[page].crop((x, y, x+TILE, y+TILE)).convert("RGB")

    intact = Image.new("RGB", (SIZE, SIZE))
    broken = intact.copy()
    pairs = []
    footprint = np.zeros((SIZE, SIZE), dtype=bool)
    for row in range(Y//64, (Y+SIZE//4+63)//64):
        for col in range(X//64, (X+SIZE//4+63)//64):
            cell = row*columns + col
            entry, frames, secondary = u("<3H", wed, tilemap+cell*10)
            assert frames == 1
            primary, = u("<H", wed, indices+entry*2)
            x, y = 4*(col*64-X), 4*(row*64-Y)
            first_pose = tile(primary)
            intact.paste(first_pose, (x, y))
            if cell in cells:
                assert secondary not in (primary, 0xFFFF) and 0 <= x <= SIZE-TILE and 0 <= y <= SIZE-TILE
                pairs.append((primary, secondary))
                footprint[y:y+TILE, x:x+TILE] = True
                broken.paste(tile(secondary), (x, y))
            else:
                broken.paste(first_pose, (x, y))
    assert len(pairs) == len(cells)
    return intact, broken, footprint, pairs, {name: digest(override/name) for name in sorted(names)}


def smooth(fraction):
    t = np.clip(fraction, 0, 1)
    return t*t*(3 - 2*t)


def main():
    video_info(SOURCE)
    source_metadata = json.loads((SOURCE.parent / "metadata.json").read_text(encoding="utf-8"))
    assert source_metadata["original_sha256"] == digest(SOURCE)
    refs = {}
    archived_refs = SOURCE.parent / "references"
    archived_refs.mkdir(exist_ok=True)
    for state in ("START", "END"):
        name = f"AR3017-GLASS01-{state}-HD.png"
        reference = ORIGINAL / "references" / name
        archived = archived_refs / name
        if not archived.exists():
            shutil.copyfile(reference, archived)
        refs[name] = digest(reference)
        assert refs[name] == digest(archived)

    override = get_path("bg2ee_game_root", required=True) / "override"
    intact, broken, footprint, pairs, map_hashes = plates(override)
    start, end = (np.asarray(im, dtype=np.float32) for im in (intact, broken))
    motion_area = Image.new("1", (SIZE, SIZE))
    # Glass silhouette, shadows revealed under it, and the shard spread in V1.
    ImageDraw.Draw(motion_area).polygon([
        (294, 350), (372, 206), (541, 104), (655, 94), (761, 237), (788, 419),
        (905, 450), (957, 658), (947, 866), (857, 926), (623, 896), (373, 864),
        (193, 768), (178, 616), (264, 484),
    ], fill=1)
    motion_area = np.asarray(motion_area)
    motion = smooth(1 - distance_transform_edt(~motion_area)/32).astype(np.float32)
    # Make the entire changed tile area opaque for the intact hold. Feather
    # outside the affected terrain and keep the frame perimeter transparent.
    matte = np.uint8(np.rint(255*smooth(1 - distance_transform_edt(~(footprint | (motion > 0)))/20)))
    assert not (matte[0].any() or matte[-1].any() or matte[:, 0].any() or matte[:, -1].any())
    OUTPUT.mkdir(exist_ok=True)
    (OUTPUT / "matte.alpha").write_bytes(matte.tobytes())
    for name, im in (("closed", intact), ("open", broken)):
        bgra = np.dstack((np.asarray(im)[:, :, ::-1], matte))
        (OUTPUT / f"{name}.bgra").write_bytes(bgra.tobytes())

    sample = (0, 6, 12, 16, 24, 37, 51, 72)
    preview = Image.new("RGB", (4*256, 2*256))
    with TemporaryDirectory(prefix="ar3017-glass-", dir=ROOT / ".tmp") as tmp:
        raw = Path(tmp) / "source.rgb"
        prepared = Path(tmp) / "prepared.rgb"
        ffmpeg("-i", SOURCE, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == COUNT*SIZE**2*3
        video = np.memmap(raw, dtype=np.uint8, mode="r", shape=(COUNT, SIZE, SIZE, 3))
        first_error = np.abs(start-video[0]).mean()
        last_error = np.abs(end-video[-1]).mean()
        assert first_error < np.abs(end-video[0]).mean()
        assert last_error < np.abs(start-video[-1]).mean()
        corrections = [gaussian_filter(plate-frame, (18, 18, 0)).clip(-20, 20)
                       for plate, frame in ((start, video[0]), (end, video[-1]))]
        with prepared.open("wb") as out:
            for index in range(COUNT):
                phase = smooth((index-10)/15)
                fixed = start + (end-start)*phase
                bias = corrections[0]*(1-phase) + corrections[1]*phase
                weight = (motion*smooth(index/4)*smooth((COUNT-1-index)/12))[:, :, None]
                result = np.uint8(np.rint(np.clip(fixed + (video[index]+bias-fixed)*weight, 0, 255)))
                if index in sample:
                    slot = sample.index(index)
                    preview.paste(Image.fromarray(result).resize((256, 256), Image.Resampling.LANCZOS),
                                  (256*(slot%4), 256*(slot//4)))
                out.write(result.tobytes())
        del video
        ffmpeg("-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{SIZE}x{SIZE}",
               "-framerate", FPS, "-i", prepared, "-an", "-c:v", "libx264", "-preset", "fast",
               "-crf", 15, "-g", 1, "-threads", 6, "-pix_fmt", "yuv420p", "-movflags",
               "+faststart", OUTPUT / "open.mp4")
    profile = video_info(OUTPUT / "open.mp4")
    assert (profile["codec_name"], profile["pix_fmt"], profile["has_b_frames"]) == ("h264", "yuv420p", 0)
    preview.save(RUN / "apercu.jpg", quality=92)
    report = {
        "area": AREA, "object": OBJECT, "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": digest(SOURCE), "references": refs,
        "world_rect": [X, Y, SIZE//4, SIZE//4], "media_size": [SIZE, SIZE],
        "fps": FPS, "frames": COUNT, "break_frame_zero_based": 16,
        "render_order": ["terrain", "GLASS01", "sprites"],
        "audio": "native CUT210A sound cues", "tile_pairs": pairs, "map": map_hashes,
        "assets": {path.name: digest(path) for path in sorted(OUTPUT.iterdir())},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
