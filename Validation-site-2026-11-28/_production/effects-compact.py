"""Build smaller display atlases from the reviewed HD comparison frames."""
import json
import re
import runpy
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "Sorts-21"
OUT = HERE / "effects-compact"
SIZE = 420


def main():
    make_atlas = runpy.run_path(str(HERE / "sort-isole.py"))["make_atlas"]
    page = (BOARD / "index.html").read_text(encoding="utf-8")
    spells = json.loads(re.search(r"^const gallery = (.+);$", page, re.M).group(1))
    OUT.mkdir(exist_ok=True)
    variants = {}
    for spell in spells:
        if spell["size"] <= SIZE:
            continue
        ratio = SIZE / spell["size"]
        source = spell["hd"]
        with Image.open(BOARD / "assets" / source["image"]) as atlas:
            if atlas.width * atlas.height < 3_000_000:
                continue
            tiles = []
            for frame in source["frames"]:
                if not frame:
                    tiles.append(None)
                    continue
                x, y, w, h, dx, dy = frame
                image = atlas.crop((x, y, x+w, y+h))
                image = image.resize((max(1, round(w*ratio)), max(1, round(h*ratio))),
                                     Image.Resampling.NEAREST)
                tiles.append((image, dx, dy))
        compact = make_atlas(tiles, spell["id"]+"-hd-compact", 1, (0, 0), OUT)
        compact["maxSize"] = SIZE
        for frame, original in zip(compact["frames"], source["frames"]):
            if frame:
                frame.extend(original[2:4])
        variants[spell["id"]] = compact
        print(spell["id"], flush=True)
    (OUT / "atlas.json").write_text(json.dumps(variants), encoding="utf-8")


if __name__ == "__main__":
    main()
