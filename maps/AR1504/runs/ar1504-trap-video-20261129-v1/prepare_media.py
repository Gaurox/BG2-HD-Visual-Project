"""Prepare the two native-size Spellhold wall transitions for the WED player."""

from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter


RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path

SOURCES = RUN.parents[1] / "animations/TRAP01/sources"
WORK = ROOT / ".tmp/ar1504-trap-video-20261129-v1"
AREA, OBJECT = "AR1504", "TRAP01"
SIZE, PROXY = (1792, 1344), (448, 336)
WORLD_RECT = [198, 140.25, 448, 336]
FPS, COUNT = 24, 39
CLIPS = {"close": "MiniMax_H3_00176_", "open": "MiniMax_H3_00177_"}
PLATES = {"open": "AR1504-TRAP01-paroi-retractee-HD.png",
          "closed": "AR1504-TRAP01-paroi-avancee-HD.png"}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def ffmpeg(*args, **kwargs):
    return subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)],
                          check=True, **kwargs)


def ramp(value):
    t = np.clip(value, 0, 1)
    return t * t * (3 - 2 * t)


def plane_to_full(plane):
    return np.asarray(Image.fromarray(plane.astype(np.float32)).resize(SIZE, Image.Resampling.BILINEAR))


def proxy(image):
    return np.asarray(image.resize(PROXY, Image.Resampling.LANCZOS), dtype=np.float32)


def make_matte(endpoints):
    # The generated slab briefly crosses the dark foreground edge. Include its
    # sweep and the surrounding floor, then blend to the native static scenery.
    sweep = Image.new("1", PROXY)
    ImageDraw.Draw(sweep).polygon(
        [(15, 132), (245, 23), (307, 37), (372, 106), (370, 188), (392, 240),
         (283, 291), (114, 323), (48, 313), (26, 256), (20, 193)], fill=1)
    delta = np.max(np.abs(endpoints["open"] - endpoints["closed"]), axis=2)
    active = np.asarray(sweep) | (gaussian_filter(delta, 1.0) > 4)
    distance = distance_transform_edt(~active)
    y, x = np.mgrid[:PROXY[1], :PROXY[0]]
    border = np.minimum.reduce([x, y, PROXY[0] - 1 - x, PROXY[1] - 1 - y])
    matte = ramp(1 - distance / 12) * ramp((border - 2) / 10)
    return np.uint8(np.rint(255 * plane_to_full(matte)))


def archive_reference_pair():
    for direction, clip in CLIPS.items():
        folder = SOURCES / clip
        graph = json.loads((folder / "api-prompt.json").read_bytes())
        expected = [node["is_changed"][0] for node in graph.values()
                    if node.get("class_type") == "LoadImage"]
        names = list(PLATES.values())
        if direction == "open":
            names.reverse()
        references = folder / "references"
        references.mkdir(exist_ok=True)
        for name, sha in zip(names, expected, strict=True):
            target = references / name
            if not target.is_file():
                source = ROOT / ".tmp/custom-candidate/minimax-4x3-2.3mp-native" / name
                if not source.is_file():
                    source = Path.home() / "Desktop" / name
                if digest(source) != sha:
                    raise ValueError(f"Reference differs from MiniMax source: {source}")
                shutil.copy2(source, target)
            if digest(target) != sha:
                raise ValueError(f"Archived reference differs: {target}")


def remove_stock_sounds(source, target):
    # BCS releases serialize each action as its own AC-delimited record.
    # Match only the two PlaySound records in this zone and preserve all other bytes.
    data = source.read_bytes()
    for cue in (b"AMB_D01A", b"AMB_D01B"):
        block = re.compile(rb'(?m)^AC\r?\n26OB\r?\n(?:(?!^AC\r?$)[^\n]*\n){1,10}'
                           rb'[^\n]*"' + cue + rb'" "" AC\r?\n')
        data, count = block.subn(b"", data)
        if count != 1:
            raise ValueError(f"Expected exactly one native PlaySound action for {cue!r}")
    target.write_bytes(data)


def conform_clip(source, direction, start, end, matte, output, tmp):
    decoded = tmp / "decoded.rgb"
    ffmpeg("-i", source, "-map", "0:v:0", "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    if decoded.stat().st_size != COUNT * SIZE[0] * SIZE[1] * 3:
        raise ValueError(f"Unexpected resolution or frame count for {source}")
    frames = np.memmap(decoded, dtype=np.uint8, mode="r", shape=(COUNT, SIZE[1], SIZE[0], 3))
    composed = tmp / "composite.rgb"
    preview = Image.new("RGB", (896, 376))
    labels = ImageDraw.Draw(preview)
    selected = [0, 6, 10, 14, 18, 22, 28, 38]
    far_padding = distance_transform_edt(matte == 0) > 8
    first, last = np.asarray(start, dtype=np.float32), np.asarray(end, dtype=np.float32)
    with composed.open("wb") as stream:
        for index, frame in enumerate(frames):
            scene = np.asarray(frame, dtype=np.float32)
            fade_in = ramp(index / 5)
            fade_out = ramp((index - 22) / 8)
            scene = first + (scene - first) * fade_in
            scene += (last - scene) * fade_out
            result = np.uint8(np.rint(scene))
            if index in selected:
                slot = selected.index(index)
                x, y = slot % 4 * 224, slot // 4 * 188
                image = Image.fromarray(result)
                image = Image.composite(image, end, Image.fromarray(matte))
                preview.paste(image.resize((224, 168), Image.Resampling.LANCZOS), (x, y))
                labels.text((x+5, y+169), f"{direction} {index / FPS:.2f}s", fill="white")
            result[far_padding] = 0
            stream.write(result.tobytes())
    del frames
    preview.save(RUN / f"{direction}-apercu.jpg", quality=92)
    ffmpeg("-f", "rawvideo", "-pix_fmt", "rgb24", "-video_size", "1792x1344", "-framerate", FPS,
           "-i", composed, "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p",
           "-c:v", "libx264", "-threads", 6, "-preset", "fast", "-crf", 16, "-g", 1, "-bf", 0,
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
           "-movflags", "+faststart", output / f"{direction}.mp4")
    ffmpeg("-i", source, "-map", "0:a:0", "-map_metadata", "-1", "-ar", 48000, "-ac", 2,
           "-af", "highpass=f=28,volume=-3dB,afade=t=in:d=0.012,afade=t=out:st=1.60:d=0.025",
           "-c:a", "pcm_s16le", output / f"{direction}.wav")


def write_report(output):
    # Resolve the unmodified area script directly from the Steam KEY.
    import bg2lib
    bifs, resources = bg2lib.load_key()
    script = next(locator for name, kind, locator in resources
                  if name.upper() == AREA and kind == 0x03EF)
    original = WORK / f"{AREA}-original.BCS"
    original.write_bytes(bg2lib.resolve_resource(bifs, script)[0])
    override = get_path("bg2ee_game_root") / "override"
    remove_stock_sounds(original, RUN / f"{AREA}.BCS")
    report = {
        "area": AREA, "object": OBJECT, "world_rect": WORLD_RECT,
        "media_size": SIZE, "fps": FPS, "frames": COUNT,
        "sources": {direction: {"path": f"{clip}/{clip}.mp4",
                                "sha256": digest(SOURCES / clip / f"{clip}.mp4")}
                    for direction, clip in CLIPS.items()},
        "assets": {path.name: digest(path) for path in sorted(output.iterdir())},
        "script": {"stock_sha256": digest(original), "sha256": digest(RUN / f"{AREA}.BCS")},
        "map": {name: digest(override / name) for name in (f"{AREA}.WED", f"{AREA}.TIS")},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main():
    archive_reference_pair()
    WORK.mkdir(exist_ok=True)
    output = RUN / AREA
    output.mkdir()
    references = SOURCES / CLIPS["close"] / "references"
    plates = {state: Image.open(references / file).convert("RGB") for state, file in PLATES.items()}
    if any(plate.size != SIZE for plate in plates.values()):
        raise ValueError("Incorrect plate resolution")
    matte = make_matte({state: proxy(plate) for state, plate in plates.items()})
    (output / "matte.alpha").write_bytes(matte.tobytes())
    for state, plate in plates.items():
        bgra = np.dstack((np.asarray(plate)[:, :, ::-1], matte))
        (output / f"{state}.bgra").write_bytes(bgra.tobytes())

    with tempfile.TemporaryDirectory(dir=WORK) as directory:
        for direction, clip in CLIPS.items():
            source = SOURCES / clip / f"{clip}.mp4"
            start, end = ("open", "closed") if direction == "close" else ("closed", "open")
            conform_clip(source, direction, plates[start], plates[end], matte, output, Path(directory))
            print(f"Prepared {direction}: {clip}", flush=True)
    write_report(output)


if __name__ == "__main__":
    main()
