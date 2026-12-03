"""Prepare the AR0700 dev smoke layer and patch the stock CUT01 handoff."""

import argparse
from pathlib import Path
import re
import subprocess
import sys

import numpy as np
from PIL import Image, ImageFilter


ROOT = Path(__file__).resolve().parents[3]
WIDTH, HEIGHT, FRAMES = 480, 270, 168


def smooth(low, high, values):
    weight = np.clip((values - low) / (high - low), 0.0, 1.0)
    return weight * weight * (3.0 - 2.0 * weight)


def prepare_smoke(directory):
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-xerror", "-nostdin", "-i", str(directory / "open.mp4"),
        "-vf", f"scale={WIDTH}:{HEIGHT}:flags=area", "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ])
    frames = np.frombuffer(raw, np.uint8).reshape(FRAMES, HEIGHT, WIDTH, 3)
    reference = frames[[0, -1]].astype(np.float32)
    weights = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    reference_luma = reference @ weights
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    distance = np.sqrt(((x - 253) / 103) ** 2 + ((y - 157) / 178) ** 2)
    plume = 1.0 - smooth(0.7, 1.35, distance)

    mattes = []
    with (directory / "smoke.alpha").open("xb") as output:
        for index, frame in enumerate(frames):
            rgb = frame.astype(np.float32)
            luma = rgb @ weights
            chroma = rgb.max(axis=-1) - rgb.min(axis=-1)
            change = np.abs(rgb - reference).mean(axis=-1).min(axis=0)
            lift = (luma - reference_luma).max(axis=0)
            density = smooth(5, 37, change) * (1.0 - smooth(28, 63, chroma))
            density *= np.maximum(smooth(1, 26, lift), smooth(39, 93, luma) * 0.65)
            envelope = smooth(14, 42, index) * (1.0 - smooth(116, 153, index))
            alpha = np.rint(255 * plume * envelope * density).astype(np.uint8)
            matte = Image.fromarray(alpha).filter(ImageFilter.MaxFilter(5))
            matte = matte.filter(ImageFilter.GaussianBlur(2.4))
            output.write(matte.tobytes())
            if index % 21 == 0:
                mattes.append(matte.copy())

    contact = Image.new("L", (WIDTH * 4, HEIGHT * 2))
    for i, matte in enumerate(mattes):
        contact.paste(matte, ((i % 4) * WIDTH, (i // 4) * HEIGHT))
    contact.save(directory.parent / "smoke-contact.png")


def patch_script(directory, incantation=False, large_impact=False):
    sys.path.insert(0, str(ROOT / "pipeline" / "scripts"))
    import bg2lib

    game = Path(bg2lib.GAME_DIR)
    if not incantation and any((game / "override" / name).exists() for name in ("CUT01.BCS", "CUT01.bcs")):
        raise ValueError("CUT01 already has an override. Verify it before patching.")
    bifs, resources = bg2lib.load_key()
    locator, = [loc for name, kind, loc in resources if name.upper() == "CUT01" and kind == 1007]
    stock, _ = bg2lib.resolve_resource(bifs, locator)
    source = stock.decode("ascii")
    blocks = list(re.finditer(r"(?m)^AC\n(\d+)OB\n(?:(?!^AC$)[^\n]*\n)*?[^\n]* AC\n", source))
    move, day, fade, follow = blocks[-4:]
    if [m[1] for m in (move, day, fade, follow)] != ["49", "66", "203", "120"]:
        raise ValueError("Unexpected CUT01 tail actions")
    initial_camera = '0 2576 908 0 0"" "" AC'
    if move[0].count(initial_camera) != 1 or '"Cut01a"' not in follow[0]:
        raise ValueError("Unexpected CUT01 camera or next scene")

    def action(opcode, parameters, actor="", target=""):
        objects = [actor, target, ""]
        encoded = [f'0 0 0 0 0 0 0 0 0 0 0 0 "{name}"OB\n' for name in objects]
        return f"AC\n{opcode}OB\n" + "OB\n".join(encoded) + parameters + " AC\n"

    if incantation:
        # The first loud impact peaks near 0.65 s. Give the comet's expanding
        # ground effect the whole lead-in, while SPFIREPI takes fewer frames.
        if large_impact:
            impact = (
                action(345, '3 0 0 0 0"" ""', actor="CSIren")
                + action(272, '0 2557 935 0 0"SPCOMEX1" ""')
            )
        else:
            impact = (
                action(83, '5 0 0 0 0"" ""')
                + action(345, '3 0 0 0 0"" ""', actor="CSIren")
                + action(273, '0 0 0 0 0"SPFIREPI" ""', target="CSIren")
            )
        inserted = (
            action(30, '3 0 0 0 0"AR0700HDPROM" ""')
            + fade[0]
            + action(63, '1 0 0 0 0"" ""')
            + action(345, '2 0 0 0 0"" ""', actor="CSIren")
            + action(26, '0 0 0 0 0"IRENIC04" ""', actor="CSIren")
            + action(63, '2 0 0 0 0"" ""')
            + action(83, '6 0 0 0 0"" ""')
            + action(30, '4 0 0 0 0"AR0700HDPROM" ""')
            + impact
            + action(63, '8 0 0 0 0"" ""')
        )
    else:
        inserted = (
            action(30, '1 0 0 0 0"AR0700HDPROM" ""')
            + fade[0]
            + action(63, '10 0 0 0 0"" ""')
        )
    inserted += action(30, '2 0 0 0 0"AR0700HDPROM" ""') + move[0]
    modified = (
        source[:move.start()]
        + move[0].replace(initial_camera, '0 2576 780 0 0"" "" AC')
        + day[0] + inserted + source[follow.start():]
    )
    (directory.parent / "CUT01.BCS").write_bytes(modified.encode("ascii"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media", type=Path, help="AR0700 dev media directory")
    variant = parser.add_mutually_exclusive_group()
    variant.add_argument("--incantation", action="store_true", help="Build CUT01 with SPFIREPI")
    variant.add_argument("--large-impact", action="store_true", help="Build CUT01 with the comet impact VVC")
    args = parser.parse_args()
    incantation = args.incantation or args.large_impact
    if incantation:
        args.media.parent.mkdir(parents=True, exist_ok=True)
    patch_script(args.media, incantation, args.large_impact)
    if not incantation:
        prepare_smoke(args.media)
