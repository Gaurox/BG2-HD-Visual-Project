"""Conform the native-resolution MiniMax clip to the existing Gate02 player."""

import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageChops

RUN = Path(__file__).resolve().parent
PREVIOUS = RUN.with_name("ar2800-gate02-video-20261129-v1")
recipe = runpy.run_path(str(PREVIOUS / "prepare_media.py"))
ROOT = recipe["ROOT"]
SOURCE = RUN.parents[1] / "animations/GATE02/sources/po1-hd/po1.mp4"
OUTPUT = RUN / "AR2800"
W, H, FPS, COUNT = (recipe[name] for name in ("W", "H", "FPS", "COUNT"))
REPLACED = ("open.mp4", "open.wav")


def main():
    digest, ffmpeg, video_info = (recipe[name] for name in ("digest", "ffmpeg", "video_info"))
    smooth = recipe["smooth"]
    video_info(SOURCE, W, H)
    baseline = json.loads((PREVIOUS / "media.json").read_bytes())
    override = recipe["get_path"]("bg2ee_game_root", required=True) / "override"
    closed, opened, footprint, pairs, polygons, map_hashes = recipe["plates"](override)
    if (map_hashes != baseline["map"] or pairs != baseline["tile_pairs_open_closed"] or
            list(polygons) != baseline["wed_polygons_open_closed"]):
        raise RuntimeError("Le terrain installé diffère du contrat de GATE02.")
    for pose, image in (("01-fermee", closed), ("02-ouverte", opened)):
        with Image.open(SOURCE.parent / "references" / f"AR2800-GATE02-{pose}.png") as reference:
            if reference.size != (W, H) or ImageChops.difference(image, reference.convert("RGB")).getbbox():
                raise RuntimeError(f"Référence HD différente du terrain : {pose}")

    motion, _ = recipe["motion_matte"](footprint)
    start, end = (np.asarray(image, dtype=np.float32) for image in (closed, opened))
    OUTPUT.mkdir()
    ffmpeg("-i", SOURCE, "-map", "0:a:0", "-ar", 48_000, "-c:a", "pcm_s16le", OUTPUT / "open.wav")
    with TemporaryDirectory(prefix="ar2800-gate02-hd-", dir=ROOT / ".tmp") as temporary:
        raw = Path(temporary) / "source.rgb"
        prepared = Path(temporary) / "prepared.rgb"
        ffmpeg("-i", SOURCE, "-map", "0:v:0", "-pix_fmt", "rgb24", "-f", "rawvideo", raw)
        if raw.stat().st_size != COUNT*W*H*3:
            raise RuntimeError("Taille inattendue pour les images décodées.")
        frames = np.memmap(raw, dtype=np.uint8, mode="r", shape=(COUNT, H, W, 3))
        sample = motion[:, :, 0] > .9
        for frame, matching, other in ((frames[0][sample], start[sample], end[sample]),
                                       (frames[-1][sample], end[sample], start[sample])):
            if np.abs(frame-matching).mean() >= np.abs(frame-other).mean():
                raise RuntimeError("Les poses du clip ne suivent pas le sens fermé vers ouvert.")
        with prepared.open("wb") as stream:
            for index in range(COUNT):
                phase = float(smooth((index-24)/32))
                terrain = start + (end-start)*phase
                # Preserve the generated movement and use the exact terrain at both joins.
                weight = motion * float(smooth(index/8)*smooth((COUNT-1-index)/7))
                frame = np.uint8(np.rint(np.clip(terrain + (frames[index]-terrain)*weight, 0, 255)))
                stream.write(frame.tobytes())
        del frames
        ffmpeg("-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
               "-framerate", FPS, "-i", prepared, "-an", "-vf", "scale=out_color_matrix=bt709",
               "-c:v", "libx264", "-preset", "fast", "-crf", 16, "-g", 1, "-threads", 6,
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "iec61966-2-1", "-movflags", "+faststart", OUTPUT / "open.mp4")
    profile = video_info(OUTPUT / "open.mp4", W, H)
    if (profile["codec_name"], profile["pix_fmt"], profile["has_b_frames"]) != ("h264", "yuv420p", 0):
        raise RuntimeError("Le MP4 ne respecte pas le contrat du lecteur.")
    source_hash = digest(SOURCE)
    baseline.update({
        "original": SOURCE.relative_to(ROOT).as_posix(),
        "original_sha256": source_hash,
        "source": SOURCE.relative_to(ROOT).as_posix(),
        "source_sha256": source_hash,
        "source_profile": "MiniMax H3 natif 1920 × 2560",
        "references": {p.name: digest(p) for p in sorted((SOURCE.parent / "references").glob("*.png"))},
        "reused_media": PREVIOUS.relative_to(ROOT).as_posix(),
        "assets": baseline["assets"] | {name: digest(OUTPUT / name) for name in REPLACED},
    })
    (RUN / "media.json").write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
