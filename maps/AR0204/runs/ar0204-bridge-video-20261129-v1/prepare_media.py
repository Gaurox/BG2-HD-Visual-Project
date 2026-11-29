"""Conform the selected H3 clip to the x4 AR0204 map plates."""

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter


RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
SOURCE_NAME = "MiniMax_H3_00145_.mp4"
SOURCE = RUN.parent.parent / "animations/BRIDGE01/sources" / Path(SOURCE_NAME).stem / SOURCE_NAME
PLATES = RUN.parent / "bridge01-faisabilite-20261129-v1/cadrage-halo-carre-1152"
WORK = ROOT / ".tmp/ar0204-bridge-video-20261129-v1"
ASSETS = RUN / "AR0204"
FPS, COUNT, INPUT, SIZE, PROXY = 24, 124, 1024, 1152, 256


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", *map(str, args)], check=True)


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def proxy(image):
    return np.asarray(image.resize((PROXY, PROXY), Image.Resampling.LANCZOS), dtype=np.float32)


def resize_plane(plane, size=SIZE):
    return np.asarray(Image.fromarray(plane.astype(np.float32)).resize((size, size), Image.Resampling.BILINEAR))


def load_plates():
    images = []
    for state in ("start", "end"):
        with Image.open(PLATES / f"AR0204-BRIDGE01-{state}.png") as image:
            assert image.size == (SIZE, SIZE)
            images.append(image.convert("RGB"))
    return images


def make_mattes(start, end):
    # The selected clip's deck and halo sweep. The polygon includes the tip as
    # it goes behind the dome and the leftward excursion, with room to feather.
    video_core = Image.new("1", (PROXY, PROXY))
    ImageDraw.Draw(video_core).polygon(
        [(48, 109), (63, 62), (73, 37), (89, 25), (140, 18),
         (191, 21), (198, 52), (203, 100), (184, 148), (164, 180),
         (151, 204), (103, 209), (78, 183), (65, 150)], fill=1
    )
    video_distance = distance_transform_edt(~np.asarray(video_core))
    video_matte = resize_plane(smooth(1 - video_distance / 12))

    endpoint_delta = np.max(np.abs(start - end), axis=2)
    endpoint_core = gaussian_filter(endpoint_delta, 0.9) > 5
    hold_core = endpoint_core | (video_distance <= 12)
    hold_distance = distance_transform_edt(~hold_core)
    y, x = np.mgrid[:PROXY, :PROXY]
    border = np.minimum.reduce([x, y, PROXY - 1 - x, PROXY - 1 - y])
    matte_proxy = smooth(1 - hold_distance / 10) * smooth((border - 2) / 8)
    matte = np.uint8(np.rint(resize_plane(matte_proxy) * 255))
    assert not (matte[0].any() or matte[-1].any() or matte[:, 0].any() or matte[:, -1].any())
    anchor = (hold_distance > 10) & (endpoint_delta < 3)
    assert anchor.sum() > 10_000
    return video_matte, matte, anchor


def composite():
    decoded = WORK / "source.rgb"
    ffmpeg("-i", SOURCE, "-map", "0:v:0", "-an", "-pix_fmt", "rgb24", "-f", "rawvideo", decoded)
    assert decoded.stat().st_size == COUNT * INPUT * INPUT * 3
    source = np.memmap(decoded, mode="r", dtype=np.uint8, shape=(COUNT, INPUT, INPUT, 3))
    start_image, end_image = load_plates()
    start, end = [np.asarray(image, dtype=np.float32) for image in (start_image, end_image)]
    start_small, end_small = [proxy(image) for image in (start_image, end_image)]
    motion_alpha, matte, anchor = make_mattes(start_small, end_small)
    Image.fromarray(matte).save(RUN / "matte.png")
    (ASSETS / "matte.alpha").write_bytes(matte.tobytes())
    for state, plate in (("start", start_image), ("end", end_image)):
        bgra = np.empty((SIZE, SIZE, 4), dtype=np.uint8)
        bgra[:, :, :3] = np.asarray(plate)[:, :, ::-1]
        bgra[:, :, 3] = matte
        (ASSETS / f"{state}.bgra").write_bytes(bgra.tobytes())

    sheet_indices = (0, 12, 30, 48, 66, 84, 96, 105, 111, 123)
    sheet = Image.new("RGB", (5 * 240, 2 * 260))
    label = ImageDraw.Draw(sheet)
    raw = WORK / "composite.rgb"
    weight = gaussian_filter(anchor.astype(np.float32), 20)
    with raw.open("wb") as stream:
        for index, rgb in enumerate(source):
            if index in (0, COUNT - 1):
                frame = np.asarray(start_image if index == 0 else end_image)
            else:
                motion_image = Image.fromarray(rgb)
                small = proxy(motion_image)
                motion = np.asarray(motion_image.resize((SIZE, SIZE), Image.Resampling.LANCZOS), dtype=np.float32)
                plate_weight = smooth((index - 32) / 59)
                plate = start + (end - start) * plate_weight
                for channel in range(3):
                    # Correct the clip's slight color variation against pixels
                    # known to be outside the animated object and spell.
                    target = start_small[:, :, channel]
                    observed = small[:, :, channel]
                    gain = np.clip(np.median((target[anchor] + 16) / (observed[anchor] + 16)), 0.88, 1.12)
                    residual = np.clip(target - observed * gain, -20, 20)
                    bias = gaussian_filter(residual * anchor, 20) / np.maximum(weight, 0.05)
                    motion[:, :, channel] = motion[:, :, channel] * gain + resize_plane(bias)
                fade_in = smooth(index / 8)
                fade_out = smooth((COUNT - 1 - index) / 16)
                mix = motion_alpha[:, :, None] * (fade_in * fade_out)
                frame = np.uint8(np.rint(np.clip(plate + (motion - plate) * mix, 0, 255)))
            if index in sheet_indices:
                slot = sheet_indices.index(index)
                x, y = slot % 5 * 240, slot // 5 * 260
                sheet.paste(Image.fromarray(frame).resize((240, 240), Image.Resampling.LANCZOS), (x, y))
                label.text((x + 4, y + 242), f"{index / FPS:.2f}s", fill="white")
            stream.write(frame.tobytes())
            if index % 24 == 0:
                print(f"Composited {index}/{COUNT}", flush=True)
    sheet.save(RUN / "raccords.jpg", quality=94)
    return raw, matte


def encode_video(raw, matte):
    codec = [
        "-an", "-vf", "scale=out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264",
        "-threads", "6", "-preset", "fast", "-crf", "16", "-g", "1", "-bf", "0",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "iec61966-2-1",
        "-movflags", "+faststart",
    ]
    padding = distance_transform_edt(matte == 0) > 12
    size = SIZE * SIZE * 3
    for name, order in (("close", range(COUNT)), ("open", range(COUNT - 1, -1, -1))):
        dst = ASSETS / f"{name}.mp4"
        args = [
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "rawvideo",
            "-pixel_format", "rgb24", "-video_size", f"{SIZE}x{SIZE}", "-framerate",
            str(FPS), "-i", "pipe:0", *codec, str(dst),
        ]
        with raw.open("rb") as stream, subprocess.Popen(args, stdin=subprocess.PIPE) as process:
            for index in order:
                stream.seek(index * size)
                frame = np.frombuffer(stream.read(size), np.uint8).reshape(SIZE, SIZE, 3).copy()
                frame[padding] = 0
                process.stdin.write(frame.tobytes())
            process.stdin.close()
            if process.wait():
                raise RuntimeError(f"Failed to encode {dst}")
        print(f"Encoded {dst}", flush=True)


def encode_audio():
    for name in ("close", "open"):
        filters = ["aresample=48000", "apad", "atrim=end_sample=248000", "volume=-3dB", "highpass=f=28"]
        if name == "open":
            filters.append("areverse")
        filters += ["afade=t=in:st=0:d=0.012", "afade=t=out:st=5.149:d=0.018"]
        ffmpeg("-i", SOURCE, "-map_metadata", "-1", "-map", "0:a:0", "-af",
               ",".join(filters), "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", ASSETS / f"{name}.wav")


def write_report():
    report = {
        "area": "AR0204",
        "object": "BRIDGE01",
        "source": SOURCE.name,
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "world_rect": [3344, 2224, 288, 288],
        "media_size": [SIZE, SIZE],
        "fps": FPS,
        "frames": COUNT,
        "puzzle_direction": "close.mp4",
        "assets": {item.name: hashlib.sha256(item.read_bytes()).hexdigest()
                   for item in sorted(ASSETS.iterdir())},
    }
    (RUN / "media.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    ASSETS.mkdir(exist_ok=True)
    raw, matte = composite()
    encode_video(raw, matte)
    encode_audio()
    write_report()
