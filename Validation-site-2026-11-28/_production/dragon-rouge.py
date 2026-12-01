"""Export an assembled profile pose from the installed contextual Q3m catalog."""
import argparse
import ast
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Sprites-prets-site"
STOCK = Path("G:/AI/BG2_Vanilla_23534562")
GAME = Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition")
sys.path.insert(0, str(ROOT.parent / "pipeline" / "scripts"))
from build_graphics_inventory import KeyIndex
from palette_oracle import read_bam_p8
from run_creature_sprite_x2 import read_sealed_catalog_index

import struct
import zlib
from palette_q3m_partners import PROFILE_BYTES, Profile

pose_source = Path(__file__).with_name("poses.py")
decoder = next(n for n in ast.parse(pose_source.read_text(encoding="utf-8")).body
               if isinstance(n, ast.FunctionDef) and n.name == "compact_frame")
exec(compile(ast.Module(body=[decoder],type_ignores=[]), str(pose_source), "exec"))


def read_parts(stock, direction, chunk=1):
    refs = [f"MDR14{part}{chunk}{direction}" for part in range(1, 10)]
    parts = []
    for ref in refs:
        raw = stock.resolve(stock.by_key[(ref, 1000)])
        parts.append((ref, raw, read_bam_p8(raw)))
    return parts


def pose(parts):
    cycles = [item[2]["cycles"] for item in parts]
    for section, cycle in enumerate(cycles[0]):
        length = len(cycle["frame_indices"])
        if not length or any(len(r[section]["frame_indices"]) != length for r in cycles):
            continue
        slot = length // 2
        indexes = [item[section]["frame_indices"][slot] for item in cycles]
        selected = [part[2]["frames"][i] for part,i in zip(parts,indexes)]
        if sum(np.count_nonzero(f["indices"] >= 2) for f in selected) >= 512:
            return section, slot, indexes
    raise ValueError(f"Aucune silhouette complète dans {parts[0][0]}")


def rgba(stock, frame):
    pal = np.column_stack([stock["palette_rgb"], np.full(256, 255, dtype=np.uint8)])
    pal[1] = (0, 0, 0, 118)
    pal[stock["transparent"], 3] = 0
    pixels = frame["indices"]
    out = Image.fromarray(pal[pixels], "RGBA")
    return out.resize((out.width * 2, out.height * 2), Image.Resampling.NEAREST), pal


def assemble(frames, images):
    coords = [(-f["center_x"] * 2, -f["center_y"] * 2) for f in frames]
    left, top = min(p[0] for p in coords), min(p[1] for p in coords)
    right = max(x + im.width for (x, _), im in zip(coords, images))
    bottom = max(y + im.height for (_, y), im in zip(coords, images))
    canvas = Image.new("RGBA", (right-left, bottom-top))
    for (x, y), im in zip(coords, images):
        canvas.alpha_composite(im, (x-left, y-top))
    return canvas


def variant(stock, direction, with_hd, chunk):
    parts = read_parts(stock, direction, chunk)
    cycle, slot, indexes = pose(parts)
    frames = [part[2]["frames"][i] for part,i in zip(parts,indexes)]
    native, palettes = zip(*(rgba(p[2], f) for p,f in zip(parts,frames)))
    before = assemble(frames,native)
    if not with_hd:
        return before
    cat_file = GAME / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
    digest = hashlib.sha256(cat_file.read_bytes()).hexdigest()
    cat = read_sealed_catalog_index(cat_file, digest)
    routes = {r["resref"]:r for r in cat["directory"] if r["animation_id"] == "0x1200"}
    outputs, provenance = [], []
    for (ref, raw, bam), index, frame, pal in zip(parts, indexes, frames, palettes):
        route = routes[ref]
        shard = cat["shards"][route["shard_index"]]
        installed = (GAME / shard["registry"]).read_bytes()
        assert hashlib.sha256(installed).hexdigest().upper() == shard["sha256"]
        found, expected, profile, data = compact_frame(installed, route["resource_ordinal"], index)
        assert found == ref and expected in {hashlib.sha256(a).hexdigest()
                                              for a in (raw, bam["canonical"])}
        assert data["geometry"] == (frame["width"], frame["height"], frame["center_x"],
                                    frame["center_y"], bam["transparent"])
        outputs.append(Image.fromarray(profile.decode(data["I"], data["F"], pal), "RGBA"))
        provenance.append({"bam": ref, "image": index, "registre_sha256": shard["sha256"]})
    return before, assemble(frames,outputs), {"catalogue_sha256":digest, "animation":"0x1200",
                                               "cycle":cycle, "slot":slot, "parties":provenance}


def preview(stock,chunk):
    sheet=Image.new("RGB",(1200,900),"#252525")
    draw=ImageDraw.Draw(sheet)
    for direction in range(9):
        try:
            im=variant(stock,direction,False,chunk)
        except ValueError:
            continue
        im.thumbnail((390,270))
        x,y=direction%3*400,direction//3*300
        sheet.paste(im,(x+(400-im.width)//2,y),im)
        draw.text((x+8,y+274),f"Direction {direction}",fill="white")
    sheet.save(ROOT/"_production/dragon-directions.png")


def publish(stock,direction,chunk):
    before,after,meta=variant(stock,direction,True,chunk)
    union=ImageChops.lighter(before.getchannel("A"),after.getchannel("A")).getbbox()
    assert union and before.size==after.size
    assets={}
    for name,im in (("vanilla",before),("hd",after)):
        sprite=im.crop(union)
        tile=Image.new("RGB",(sprite.width+64,sprite.height+64),"#1d1b19")
        tile.paste(sprite,(32,32),sprite)
        rel=Path(f"assets/comparisons/sprites/mdr1/q3m-x2/profil/dragon-rouge-{name}.webp")
        path=OUT/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        tile.save(path,format="WEBP",lossless=True,method=6)
        with Image.open(path) as read:
            assert ImageChops.difference(read.convert("RGB"),tile).getbbox() is None
        assets[name]={"fichier":rel.as_posix(),"dimensions":list(tile.size),
                      "sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
    meta.update(pose="dragon-rouge", nom="Firkraag, dragon rouge de profil", largeur_cartes=3,
                validation="à valider", direction=direction, banque=4, bloc=chunk, **assets)
    print(json.dumps(meta,ensure_ascii=False))


if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--direction",type=int,choices=range(9))
    cli.add_argument("--chunk",type=int,choices=range(3),default=1)
    opts=cli.parse_args()
    stock=KeyIndex(STOCK)
    if opts.direction is None:
        preview(stock,opts.chunk)
    else:
        publish(stock,opts.direction,opts.chunk)
