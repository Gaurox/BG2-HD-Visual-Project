"""Conform T2 to the existing AR2100 world rectangle and native endpoints."""

import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt

RUN = Path(__file__).resolve().parent
PREVIOUS = RUN.with_name("ar2100-trap-video-20261129-v1")
recipe = runpy.run_path(str(PREVIOUS / "prepare_media.py"))
AREA, ROOT, SIDE, CROP, FPS = (recipe[key] for key in ("AREA", "ROOT", "SIDE", "CROP", "FPS"))
digest, ffmpeg, smooth, archive = (recipe[key] for key in ("digest", "ffmpeg", "smooth", "archive"))
COUNT = 124
OUTPUT = RUN / AREA


def motion_matte(delta):
    shape = Image.new("1", (1600, 1600))
    # Include T2's full runic ring, upper sparks and lit rock below it.
    points = [(8, 54), (35, 24), (105, 12), (157, 22), (186, 53), (200, 96),
              (196, 139), (162, 165), (138, 195), (90, 192), (53, 171),
              (20, 145), (5, 104)]
    ImageDraw.Draw(shape).polygon([(round(x * 1600 / 210), round(y * 1600 / 210))
                                    for x, y in points], fill=1)
    support = np.asarray(shape) | (delta > 38)
    y, x = np.mgrid[:1600, :1600]
    border = np.minimum.reduce((x, y, 1599 - x, 1599 - y))
    return (smooth(1 - distance_transform_edt(~support) / 72) * smooth(border / 56)).astype(np.float32)


def main():
    if (RUN / "media.json").exists():
        raise SystemExit("This production run is already complete")
    source = Path(sys.argv[1]).resolve(strict=True)
    baseline = json.loads((PREVIOUS / "media.json").read_bytes())
    source_root = RUN.parents[1] / "animations/TRAP/sources"
    archive(source, source_root)
    archived = source_root / source.stem / source.name
    prompt = json.loads((archived.parent / "api-prompt.json").read_bytes())
    embedded_refs = {node["inputs"]["image"]: node["is_changed"][0] for node in prompt.values()
                     if node.get("class_type") == "LoadImage"}
    if embedded_refs != baseline["references"]:
        raise ValueError("T2 uses different reference images")
    references = archived.parent / "references"
    references.mkdir(exist_ok=True)
    previous_references = (ROOT / baseline["source"]).parent / "references"
    for name, expected in embedded_refs.items():
        original = previous_references / name
        assert digest(original) == expected
        shutil.copy2(original, references / name)

    previous_media = PREVIOUS / AREA
    for name in ("open.bgra", "closed.bgra", "matte.alpha"):
        assert digest(previous_media / name) == baseline["assets"][name]
    opened, closed = (np.fromfile(previous_media / name, np.uint8).reshape(SIDE, SIDE, 4)
                      for name in ("open.bgra", "closed.bgra"))
    first, last = (pose[:, :, 2::-1].astype(np.float32) for pose in (opened, closed))
    left, top, right, bottom = CROP
    crop = np.s_[top:bottom, left:right]
    delta = np.abs(first[crop] - last[crop]).max(axis=2)
    motion = motion_matte(delta)
    matte = np.fromfile(previous_media / "matte.alpha", np.uint8).reshape(SIDE, SIDE)
    new_coverage = np.uint8(np.rint(255 * smooth(motion * 2)))
    np.maximum(matte[crop], new_coverage, out=matte[crop])
    assert not (matte[0].any() or matte[-1].any() or matte[:, 0].any() or matte[:, -1].any())

    OUTPUT.mkdir(exist_ok=True)
    matte.tofile(OUTPUT / "matte.alpha")
    for name, pose in (("open.bgra", opened), ("closed.bgra", closed)):
        pose[:, :, 3] = matte
        pose.tofile(OUTPUT / name)

    ffmpeg("-i", archived, "-map", "0:a:0", "-c:a", "pcm_s16le",
           "-af", f"aresample=48000,atrim=end_sample={COUNT * 48000 // FPS}", OUTPUT / "close.wav")
    with TemporaryDirectory(prefix="ar2100-trap-v2-", dir=ROOT / ".tmp") as folder:
        raw = Path(folder) / "T2.rgb"
        conformed = Path(folder) / "conformed.rgb"
        ffmpeg("-i", archived, "-map", "0:v:0", "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        assert raw.stat().st_size == COUNT * 1600 * 1600 * 3
        frames = np.memmap(raw, mode="r", dtype=np.uint8, shape=(COUNT, 1600, 1600, 3))
        try:
            meaningful = delta > 38
            for i, expected, other in ((0, first, last), (COUNT - 1, last, first)):
                pixels = frames[i][meaningful]
                assert np.abs(pixels - expected[crop][meaningful]).mean() < np.abs(pixels - other[crop][meaningful]).mean()
            with conformed.open("wb") as stream:
                for i in range(COUNT):
                    plate = first + (last - first) * float(smooth((i - 41) / 57))
                    weight = motion[:, :, None] * float(smooth(i / 4) * smooth((COUNT - 1 - i) / 7))
                    plate[crop] += (frames[i] - plate[crop]) * weight
                    stream.write(np.rint(plate).clip(0, 255).astype(np.uint8).tobytes())
        finally:
            del frames
        ffmpeg("-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{SIDE}x{SIDE}",
               "-framerate", FPS, "-i", conformed, "-an", "-vf", "scale=out_color_matrix=bt709",
               "-c:v", "libx264", "-preset", "fast", "-crf", 16, "-g", 1, "-threads", 6,
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "iec61966-2-1", "-movflags", "+faststart", OUTPUT / "close.mp4")
    streams = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_streams",
        "-of", "json", str(OUTPUT / "close.mp4")]))["streams"]
    video, = streams
    assert (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_read_frames"]),
            video["codec_name"], video["pix_fmt"], video["has_b_frames"]) == (SIDE, SIDE, "24/1", COUNT,
                                                                              "h264", "yuv420p", 0)
    # Preserve all quest actions. Move the post-close message by two seconds.
    previous_script = PREVIOUS / "AR2100.BCS"
    assert digest(previous_script) == baseline["script"]["sha256"]
    blocks = previous_script.read_bytes().split(b"CR\n")
    index, = (i for i, block in enumerate(blocks) if b'"Door03"OB' in block and b'"GLOBALEarQ1"' in block)
    blocks[index], count = re.subn(rb'(?m)(^63OB\n(?:[^\n]*\n){5})5( 0 0 0 0"" "" AC\n)',
                                   rb'\g<1>7\2', blocks[index])
    assert count == 1
    script = RUN / "AR2100.BCS"
    script.write_bytes(b"CR\n".join(blocks))
    baseline.update(source=archived.relative_to(ROOT).as_posix(), source_sha256=digest(archived),
                    frames=COUNT, previous=PREVIOUS.relative_to(ROOT).as_posix(),
                    assets={name: digest(OUTPUT / name) for name in baseline["assets"]},
                    script=baseline["script"] | {"sha256": digest(script)})
    (RUN / "media.json").write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
