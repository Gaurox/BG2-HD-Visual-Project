"""Encode and stage side-by-side video/WebP versions of the reviewed 21 effects."""
import hashlib
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "Sorts-21"
OUT = HERE.parent / "Test-Sorts-MP4"
COMPACT = HERE / "effects-compact"
SIZE = 480


def load_spells():
    source = (BOARD / "index.html").read_text(encoding="utf-8")
    spells = json.loads(re.search(r"^const gallery = (.+);$", source, re.M)[1])
    assert len(spells) == 21
    return spells


def raster(atlas, layer, size, background):
    frames = []
    for rec in layer["frames"]:
        image = background.copy()
        if rec:
            x, y, w, h, dx, dy = rec
            factor = SIZE / size
            left, top = round(dx * factor), round(dy * factor)
            right = round((dx + w * layer["scale"]) * factor)
            bottom = round((dy + h * layer["scale"]) * factor)
            if right > left and bottom > top:
                tile = atlas.crop((x, y, x+w, y+h)).resize(
                    (right-left, bottom-top), Image.Resampling.NEAREST)
                image.paste(tile, (left, top), tile)
        frames.append(image)
    return frames


def encode(spell, background, destination, atlases=BOARD / "assets"):
    with Image.open(atlases / spell["vanilla"]["image"]) as atlas:
        vanilla = raster(atlas, spell["vanilla"], spell["size"], background)
    with Image.open(atlases / spell["hd"]["image"]) as atlas:
        hd = raster(atlas, spell["hd"], spell["size"], background)
    native_fps, fps = spell["nativeFps"], spell["fps"]
    assert len(vanilla) * fps == len(hd) * native_fps
    packed = Image.new("RGB", (SIZE, SIZE * 2))
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{SIZE}x{2*SIZE}", "-framerate", str(fps), "-i", "-", "-an",
           "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
           "-bf", "0", "-movflags", "+faststart", str(destination)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as ffmpeg:
        for i, after in enumerate(hd):
            packed.paste(after, (0, 0))
            packed.paste(vanilla[i*native_fps//fps], (0, SIZE))
            ffmpeg.stdin.write(packed.tobytes())
        ffmpeg.stdin.close()
        if ffmpeg.wait():
            raise RuntimeError(f"Échec de l’encodage {spell['id']}")
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,avg_frame_rate,nb_frames,codec_name", "-of", "json", str(destination),
    ]))["streams"][0]
    assert (info["codec_name"], info["width"], info["height"]) == ("h264", SIZE, SIZE*2)
    assert int(info["nb_frames"]) == len(hd) and info["avg_frame_rate"] == f"{fps}/1"


def card(spell):
    title = html.escape(spell["name"])
    return f"""<figure data-effect-id="{spell['id']}">
  <div class="effect-isolated-stage" style="--compare-position:50%">
    <canvas width="1" height="1" role="img" aria-label="{title}"></canvas>
    <span class="label before">Vanilla ×1 · {spell['nativeFps']} i/s</span>
    <span class="label after">HD ×4 · {spell['fps']} i/s</span>
    <div class="line" aria-hidden="true"><span>↔</span></div>
    <input class="compare-range" type="range" min="0" max="100" value="50" aria-label="Comparer le vanilla et le HD, {title}">
  </div>
  <figcaption>{title}</figcaption>
</figure>"""


def make_background():
    background = Image.new("RGB", (SIZE, SIZE), "#0b0e0f")
    draw = ImageDraw.Draw(background)
    for p in range(0, SIZE, 15):
        draw.line((p, 0, p, SIZE), fill="#161819")
        draw.line((0, p, SIZE, p), fill="#161819")
    return background


def main():
    spells = load_spells()
    assets = OUT / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    background = make_background()
    compact = json.loads((COMPACT / "atlas.json").read_text(encoding="utf-8"))
    for spell in spells:
        clip = assets / (spell["id"] + ".mp4")
        encode(spell, background, clip)
        print(spell["id"], len(spell["hd"]["frames"]), clip.stat().st_size, flush=True)
        if spell["id"] in compact:
            spell["compactHd"] = compact[spell["id"]]
        for key in ("vanilla", "hd", "compactHd"):
            if key not in spell:
                continue
            record = spell[key]
            source = (COMPACT if key == "compactHd" else BOARD / "assets") / record["image"]
            assert hashlib.sha256(source.read_bytes()).hexdigest().upper() == record["sha256"]
            shutil.copyfile(source, assets / source.name)
    page = (HERE / "sorts-mp4.html").read_text(encoding="utf-8")
    page = page.replace("<!-- CARDS -->", "\n".join(map(card, spells)))
    for mode, filename in (("mp4", "index.html"), ("webp", "webp.html")):
        (OUT / filename).write_text(page.replace("{MODE}", mode.upper()).replace("{mode}", mode),
                                    encoding="utf-8")
    webp = (HERE / "effects-isolated.js").read_text(encoding="utf-8")
    webp = webp.replace("'../comparisons/effects/isolated/'", "'assets/'")
    (OUT / "webp.js").write_text(webp.replace("/* DATA */", json.dumps(spells)), encoding="utf-8")
    shutil.copyfile(HERE / "sorts-mp4.js", OUT / "mp4.js")


if __name__ == "__main__":
    main()
