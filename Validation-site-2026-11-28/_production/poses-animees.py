"""Build synchronized idle comparisons from pristine BAMs and installed Q3m frames."""
import argparse
import hashlib
import html
import json
import math
import re
import runpy
from functools import cache
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
tools = runpy.run_path(str(HERE / "dragon-rouge.py"))
PACKAGE = tools["OUT"]
OUTPUT = PACKAGE / "Animes"
MATTE = "#1d1b19"
FPS = 15


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Sprites:
    def __init__(self):
        path = tools["GAME"] / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
        self.catalog_sha = sha(path.read_bytes())
        self.catalog = tools["read_sealed_catalog_index"](path, self.catalog_sha)
        self.routes = {(r["animation_id"], r["resref"]): r for r in self.catalog["directory"]}
        self.stock = tools["KeyIndex"](tools["STOCK"])

    @cache
    def source(self, ref):
        raw = self.stock.resolve(self.stock.by_key[(ref, 1000)])
        bam = tools["read_bam_p8"](raw)
        return bam, {sha(raw), sha(bam["canonical"])}

    @cache
    def registry(self, number):
        entry = self.catalog["shards"][number]
        data = (tools["GAME"] / entry["registry"]).read_bytes()
        if sha(data).upper() != entry["sha256"]:
            raise ValueError(f"Registre différent du catalogue pour {entry['registry']}")
        return data

    def native_frames(self, refs, animation, cycle):
        parts = []
        for ref in refs:
            bam, source_hashes = self.source(ref)
            route = self.routes[animation, ref]
            raw = self.registry(route["shard_index"])
            indices = bam["cycles"][cycle]["frame_indices"]
            frames = {}
            for index in dict.fromkeys(indices):
                frame = bam["frames"][index]
                vanilla, palette = tools["rgba"](bam, frame)
                found, src_sha, profile, encoded = tools["compact_frame"](
                    raw, route["resource_ordinal"], index)
                geometry = (frame["width"], frame["height"], frame["center_x"],
                            frame["center_y"], bam["transparent"])
                if found != ref or src_sha not in source_hashes or encoded["geometry"] != geometry:
                    raise ValueError(f"Source ou géométrie non concordante pour {ref}/{index}")
                hd = Image.fromarray(profile.decode(encoded["I"], encoded["F"], palette), "RGBA")
                frames[index] = (-2*frame["center_x"], -2*frame["center_y"], vanilla, hd)
            parts.append((indices, frames))
        if len({len(indices) for indices, _ in parts}) != 1:
            raise ValueError(f"Longueurs de cycles différentes pour {refs}")
        return parts

    def idle_route(self, pose):
        ref, approved = re.match(r"(\w+) .* image (\d+)", pose["technique"]).groups()
        animation = next(ident for (ident, name), route in self.routes.items()
                         if name == ref and self.catalog["shards"][route["shard_index"]]["sha256"]
                         == pose["registre_sha256"])
        bam, _ = self.source(ref)
        source_cycle = next(c["index"] for c in bam["cycles"]
                            if int(approved) in c["frame_indices"]
                            and len(set(c["frame_indices"])) > 1)
        # BG2 mirror-9 uses G12 + cycle 18 for AWAKE; IWD-style sprites use SD.
        if ref.endswith("SD"):
            return animation, [ref], source_cycle
        return animation, [ref[:4] + "G12"], 18 + source_cycle % 9


def store_pair(item, parts, animation, refs, cycle, output, transparent=False):
    slots = list(zip(*(indices for indices, _ in parts)))
    distinct = list(dict.fromkeys(slots))
    if len(distinct) < 2:
        raise ValueError(f"Cycle immobile pour {item.get('nom')}")
    draw_frames = [[frames[index] for index, (_, frames) in zip(key, parts)] for key in distinct]
    bounds = []
    for entries in draw_frames:
        for x, y, vanilla, hd in entries:
            for image in (vanilla, hd):
                rect = image.getchannel("A").getbbox()
                if rect:
                    l, t, r, b = rect
                    bounds.append((x + l, y + t, x + r, y + b))
    pad = 32 if len(refs) > 1 else 16
    left = min(b[0] for b in bounds) - pad
    top = min(b[1] for b in bounds) - pad
    w = max(b[2] for b in bounds) + pad - left
    h = max(b[3] for b in bounds) + pad - top
    cols = min(len(distinct), max(1, round(math.sqrt(len(distinct)*h/(2*w)))))
    rows = math.ceil(len(distinct)/cols)
    mode = "RGBA" if transparent else "RGB"
    atlas = Image.new(mode, (2*w*cols, h*rows), (0, 0, 0, 0) if transparent else MATTE)
    visible = [set(), set()]
    for ordinal, entries in enumerate(draw_frames):
        for side in (0, 1):
            comp = Image.new("RGBA", (w, h))
            for x, y, *images in entries:
                comp.alpha_composite(images[side], (x-left, y-top))
            tile = comp
            if not transparent:
                tile = Image.new("RGB", (w, h), MATTE)
                tile.paste(comp, (0, 0), comp)
            visible[side].add(sha(tile.tobytes()))
            atlas.paste(tile, ((ordinal % cols*2 + side)*w, ordinal//cols*h))
    if min(map(len, visible)) < 2:
        raise ValueError(f"Cycle sans changement visible pour {item.get('nom')}")
    track = {pose: i for i, pose in enumerate(distinct)}
    path = Path("assets") / f"{item['pose']}.webp"
    atlas.save(output / path, lossless=True, method=4, exact=True)
    with Image.open(output / path) as decoded:
        if decoded.size != atlas.size or decoded.convert(mode).tobytes() != atlas.tobytes():
            raise ValueError(f"Atlas non conforme pour {item.get('nom')}")
        if transparent:
            matte = Image.new("RGB", atlas.size, MATTE)
            matte.paste(decoded, (0, 0), decoded)
            with Image.open(OUTPUT / path) as approved:
                if ImageChops.difference(matte, approved.convert("RGB")).getbbox():
                    raise ValueError(f"L’atlas transparent diffère de la planche validée pour {item['nom']}")
    return {"id": item["pose"], "name": item["nom"], "width": w, "height": h,
            "atlas": path.as_posix(), "columns": cols, "frames": [track[p] for p in slots],
            "animation": animation, "resources": refs, "cycle": cycle,
            "unique": len(distinct), "visible": list(map(len, visible)),
            "sha256": sha((output / path).read_bytes())}


def card(item):
    title = html.escape(item["name"])
    dragon = item["id"] == "dragon-rouge"
    dimensions = f'width="{item["width"]}" height="{item["height"]}"'
    return f"""<article id="{item['id']}" class="pose{' pose-dragon' if dragon else ''}">
  <h2>{title}</h2>
  <div class="viewer" style="--aspect:{item['width']}/{item['height']}">
    <canvas {dimensions} role="img" aria-label="{title}, HD"></canvas>
    <div class="before"><canvas {dimensions} role="img" aria-label="{title}, vanilla"></canvas></div>
    <div class="line"><span>↔</span></div>
    <span class="label left">Vanilla</span><span class="label right">HD</span>
    <input class="split" type="range" min="0" max="100" step=".1" value="50"
           aria-label="Séparation vanilla et HD, {title}">
  </div>
  <p class="files"><button type="button" data-full>Agrandir</button></p>
</article>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--transparent", type=Path, metavar="DOSSIER")
    args = parser.parse_args()
    output = args.transparent or OUTPUT
    metadata = json.loads((PACKAGE / "remplacements.json").read_text(encoding="utf-8"))
    sprites = Sprites()
    if sprites.catalog_sha != metadata["catalogue_sha256"]:
        raise ValueError("Le catalogue installé a changé depuis la planche de référence")
    (output / "assets").mkdir(parents=True, exist_ok=True)
    entries = []
    for item in metadata["poses"] + metadata["ajouts"]:
        if item["pose"] == "dragon-rouge":
            direction = item["direction"]
            # AWAKE, bank 2, chunk 0, with the same profile direction and nine tiles.
            animation, refs, cycle = item["animation"], [
                f"MDR12{part}0{direction}" for part in range(1, 10)], direction
        else:
            animation, refs, cycle = sprites.idle_route(item)
        entry = store_pair(item, sprites.native_frames(refs, animation, cycle),
                           animation, refs, cycle, output, args.transparent is not None)
        entries.append(entry)
        print(f"{entry['id']} {refs[0]} cycle {cycle}: {len(entry['frames'])} slots, "
              f"{entry['visible']} images visibles", flush=True)
    data = {"fps": FPS, "catalogue_sha256": sprites.catalog_sha, "sprites": entries}
    if args.transparent is not None:
        (output / "cycles.json").write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
        return
    template = (HERE / "poses-animees.html").read_text(encoding="utf-8")
    (OUTPUT / "index.html").write_text(template.replace("<!-- CARDS -->", "\n".join(map(card, entries)))
                                      .replace("/* DATA */", json.dumps(data, ensure_ascii=False)),
                                      encoding="utf-8")


if __name__ == "__main__":
    main()
