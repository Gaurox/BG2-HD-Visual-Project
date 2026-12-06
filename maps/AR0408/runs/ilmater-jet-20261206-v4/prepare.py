"""Build the longer, left-spreading HD jet shared by the Ilmater temples."""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

AREAS = ("AR0408", "AR0703")
ROI = (34, 10, 54, 46)
SCALE = 4
FPS, COUNT = 30, 36
PERIOD = COUNT / FPS
WIDTH, HEIGHT = (ROI[2] - ROI[0]) * SCALE, (ROI[3] - ROI[1]) * SCALE


@lru_cache
def tile(override, name, index):
    tis = (override / f"{name}.TIS").read_bytes()
    count, entry, offset, side = struct.unpack_from("<4I", tis, 8)
    assert tis[:8] == b"TIS V1  " and entry == 12 and side == 256 and index < count
    page, x, y = struct.unpack_from("<3I", tis, offset + index * entry)
    pvrz = (override / f"{name[0]}{name[2:]}{page:02d}.PVRZ").read_bytes()
    return decode_pvrz_page(pvrz).crop((x, y, x + side, y + side))


def feather(lower, upper, x):
    u = np.clip((x - lower) / (upper - lower), 0.0, 1.0)
    return u * u * (3 - 2 * u)


def wall_retouch(primary, secondary):
    y, x = np.indices(primary.shape[:2], dtype=np.float32)
    y /= SCALE
    x /= SCALE
    edge_columns = np.r_[33 * SCALE:37 * SCALE, 51 * SCALE:56 * SCALE]
    shoreline = []
    for col in edge_columns:
        near_y = int((17 + .5 * col / SCALE) * SCALE)
        sample = np.flatnonzero(primary[near_y - 9:near_y + 10, col, 3] < 110)
        if sample.size:
            shoreline.append((col / SCALE, (near_y - 9 + sample[0]) / SCALE))
    slope, intercept = np.polyfit(*np.transpose(shoreline), 1)
    wall = intercept + slope * x - y
    # The static jet has painted highlights as well as alpha holes. Retouch
    # the whole narrow strip with stone from either side along the wall plane.
    rows = (11, 14, 18, 24, 32, 39)
    center = np.interp(y, rows, (49, 47.5, 44.6, 43.5, 42.5, 41.5))
    half_width = np.interp(y, rows, (2.5, 4.1, 5.5, 5.3, 5.1, 4.8))
    corridor = 1 - feather(half_width, half_width + 1.45, np.abs(x - center))
    retouch_alpha = corridor * feather(10.75, 12.1, y) * feather(.02, .38, wall)
    dry = (primary[..., 3] >= 252) & (secondary[..., 3] <= 4) & (wall > .35)
    donors = distance_transform_edt(~dry, return_distances=False, return_indices=True)
    stone = primary[tuple(donors)][..., :3].astype(np.float32)
    iy, ix = np.indices(x.shape)
    diagonal = int(round(9.25 * SCALE * slope))
    offset = int(round(9.25 * SCALE))
    left = stone[np.clip(iy - diagonal, 0, 255), np.clip(ix - offset, 0, 255)]
    right = stone[np.clip(iy + diagonal, 0, 255), np.clip(ix + offset, 0, 255)]
    balance = feather(-3, 3, x - center)[..., None]
    colors = left * (1 - balance) + right * balance
    # Keep the recess dark where the wet stone meets the spout.
    recess = np.exp(-((x - (47.4 - .20 * (y - 13))) / 2.6) ** 2 - ((y - 12.2) / 3.0) ** 2)
    colors *= 1 - .69 * recess[..., None]
    return np.dstack((colors, retouch_alpha * 255)).round().astype(np.uint8)


def spot(x, y, x0, y0, rx, ry, strength, tilt=0):
    dx = x - x0 - tilt * (y - y0)
    radius = np.sqrt((dx / rx) ** 2 + ((y - y0) / ry) ** 2)
    return strength * (1 - feather(.33, 1.10, radius))


def build_releases():
    rng = np.random.default_rng(59133)
    releases = []
    drops_per_lane = 37
    for lane, stride in enumerate((-2.5, 0.0, 2.45)):
        for i in range(drops_per_lane):
            onset = (i + lane / 3 + rng.uniform(-.35, .35)) * PERIOD / drops_per_lane
            travel = rng.uniform(.42, .55)
            lateral = stride + rng.uniform(-1.35, 1.35)
            radius = rng.uniform(.43, .81)
            glint = rng.uniform(.66, 1.0)
            releases.append((onset, travel, lateral, radius, glint))
    return releases


def droplet_canvas(time, releases):
    iy, ix = np.indices((HEIGHT, WIDTH))
    x, y = (ix + .5) / SCALE + ROI[0], (iy + .5) / SCALE + ROI[1]
    result = Image.new("RGBA", (WIDTH, HEIGHT))

    def paint(alpha, color):
        pixels = np.zeros((HEIGHT, WIDTH, 4), dtype=np.uint8)
        pixels[..., :3] = color
        pixels[..., 3] = np.rint(np.clip(alpha, 0, 1) * 255).astype(np.uint8)
        result.alpha_composite(Image.fromarray(pixels))

    for i, (release, travel, lateral, radius, glint) in enumerate(releases):
        age = (time - release) % PERIOD
        left_spread = 3.20 * float(np.clip(-lateral / 3.5, 0, 1))
        end_x = 41.55 + lateral * .85 - left_spread
        end_y = 17 + .50 * end_x + 3.10
        if age < travel:
            phase = age / travel
            x0 = 48.65 - 7.10 * (1 - (1 - phase) ** 1.65)
            x0 += lateral * (.20 + .80 * feather(0, .28, phase) - .15 * phase)
            x0 -= left_spread * feather(.12, .83, phase)
            y0 = 13.5 + (end_y - 13.5) * (.50 * phase + .50 * phase ** 2)
            width = radius * (1 - .16 * phase)
            height = radius * (1.25 + .95 * phase)
            fade = float(feather(0, .06, phase) * (1 - feather(.93, 1.0, phase)))
            paint(spot(x, y, x0, y0, width + .23, height + .30, .65 * fade, -.17), (41, 69, 92))
            paint(spot(x, y, x0, y0, width, height, .85 * fade, -.17), (103, 140, 164))
            paint(spot(x, y, x0 + .12, y0 - .23, width * .61, height * .68,
                       glint * fade, -.20), (190, 213, 227))
            if i % 3 == 0 and phase > .19:
                drift = .66 if i % 2 else -.54
                paint(spot(x, y, x0 + drift, y0 - 1.6, .39, .73,
                           .66 * fade, -.17), (135, 174, 193))
        elif i % 5 == 0 and age < travel + .14:
            progress = (age - travel) / .14
            impact = (1 - progress) ** 1.2
            for sign in (-1, 1):
                reach = float(np.clip(end_x - ROI[0] - 1.15, 0, 2.15)) if sign < 0 else 2.15
                paint(spot(x, y, end_x + sign * (0.32 + progress * reach),
                           end_y - 1.25 * np.sin(np.pi * progress), .41, .47,
                           .74 * impact), (180, 213, 226))
    return result


def texture_padding(image):
    rgba = np.asarray(image).copy()
    clear = rgba[..., 3] == 0
    donors = distance_transform_edt(clear, return_distances=False, return_indices=True)
    rgba[clear, :3] = rgba[tuple(donors)][clear, :3]
    return rgba


def source_composite(primary, secondary, water):
    secondary = secondary.copy()
    secondary.putalpha(secondary.getchannel("A").point(lambda a: a // 2))
    return Image.alpha_composite(Image.alpha_composite(water, primary), secondary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New output directory")
    parser.add_argument("--override", type=Path, help="BG2EE HD source resources; defaults to Steam dev")
    args = parser.parse_args()
    override = args.override or get_path("bg2ee_game_root") / "override"
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    primary, secondary = (tile(override, AREAS[0], index) for index in (59, 133))
    assert primary.tobytes() == tile(override, AREAS[1], 59).tobytes()
    assert secondary.getchannel("A").tobytes() == tile(override, AREAS[1], 133).getchannel("A").tobytes()
    roi = tuple(value * SCALE for value in ROI)
    retouch = Image.fromarray(wall_retouch(np.asarray(primary), np.asarray(secondary))).crop(roi)
    sprites, in_context, payload = [], [], bytearray()
    releases = build_releases()
    for phase in range(COUNT):
        jet = droplet_canvas(phase / FPS, releases)
        overlay = Image.alpha_composite(retouch, jet)
        rgba = texture_padding(overlay)
        payload.extend(rgba[..., [2, 1, 0, 3]].tobytes())
        sprites.append(jet)
        preview = source_composite(primary, secondary, tile(override, "YFTX6Q", phase))
        preview.alpha_composite(overlay, roi[:2])
        in_context.append(preview.crop((100, 8, 228, 199)).convert("RGB"))

    assert len({frame.getchannel("A").tobytes() for frame in sprites}) == COUNT
    assert len(payload) == COUNT * WIDTH * HEIGHT * 4
    for image in sprites:
        box = image.getbbox(alpha_only=True)
        assert box and 0 < box[0] < box[2] < WIDTH and box[1] > 0 and box[3] < HEIGHT
    y, x = np.indices((HEIGHT, WIDTH), dtype=np.float64) / SCALE
    x += ROI[0]
    y += ROI[1]
    body = (y >= 17) & (y < .5 * x + 16.30) & (x > 35.8) & (x < 51)
    stock_alpha = np.asarray(secondary.getchannel("A").crop(roi))[body].sum() / 255
    mean_alpha = np.mean([np.asarray(s.getchannel("A"))[body].sum() / 255 for s in sprites])
    (output / "jet.bgra").write_bytes(payload)
    sprites[0].save(output / "jet-transparent.webp", save_all=True, append_images=sprites[1:],
                    duration=[33, 33, 34] * (COUNT // 3), lossless=True, loop=0)
    in_context[0].save(output / "jet-apercu.webp", save_all=True, append_images=in_context[1:],
                       duration=[33, 33, 34] * (COUNT // 3), lossless=True, loop=0)
    sheet = Image.new("RGB", (4 * 128, 218), (28, 29, 33))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 15)
    for i, phase in enumerate((0, 3, 6, 9)):
        sheet.paste(in_context[phase], (i * 128, 23))
        draw.text((i * 128 + 6, 3), f"{phase / FPS:.2f} s", font=font, fill="white")
    sheet.save(output / "jet-phases.png")
    report = {
        "areas": AREAS, "world_rect": [448 + ROI[0], 256 + ROI[1], WIDTH // SCALE, HEIGHT // SCALE],
        "size": [WIDTH, HEIGHT], "fps": FPS, "frames": COUNT,
        "duration_seconds": PERIOD, "transparent_frames": COUNT,
        "world_art_source": {"primary_tile": 59, "secondary_tile": 133},
        "jet_body_alpha_area_hd_pixels": {"original": round(stock_alpha), "animation_mean": round(mean_alpha)},
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    (output / "production.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
