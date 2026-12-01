"""Package 21 accepted effect cycles for the local slider board."""
import html
import json
import math
import runpy
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
base = runpy.run_path(str(HERE / "sort-isole.py"))
ROOT = base["ROOT"]
OUT = HERE.parent / "Sorts-21"

SPELLS = [
    ("SPFIREPI", 0, "Boule de feu · explosion"),
    ("SPLIGHTB", 2, "Éclair"),
    ("SPICESTM", 2, "Tempête de glace"),
    ("SPCCOLDL", 2, "Cône de froid"),
    ("SPCHROMI", 0, "Orbe chromatique"),
    ("STNKCLDD", 0, "Nuage puant"),
    ("SPPRISM2", 0, "Vortex prismatique"),
    ("OHRFEAR", 0, "Terreur · visage spectral"),
    ("WEBBOMB", 0, "Toile d’araignée"),
    ("SPENTAXI", 0, "Enchevêtrement"),
    ("SPHOLMIG", 0, "Puissance divine"),
    ("SPUNHBLT", 0, "Foudre impie"),
    ("SPHOLYWD", 0, "Parole sacrée"),
    ("SPDEATH3", 0, "Mort · apparition spectrale"),
    ("SPHEALIN", 0, "Soin · énergie curative"),
    ("SPARMOR2", 0, "Armure enchantée"),
    ("SPMIRROI", 0, "Image miroir"),
    ("SPPROIMG", 0, "Projection d’image"),
    ("SPRAISED", 0, "Rappel à la vie"),
    ("SPSTONES", 0, "Peau de pierre"),
    ("SPWIRBLA", 0, "Tourbillon de lames"),
]


def make_spell(resref, cycle, title):
    load, sha, trim = (base[k] for k in ("load", "sha", "trim"))
    selection = load(ROOT / f"effects/index/selections/{resref}.json")
    contract = selection["contract"]
    assert selection["mode"] == "x4" and selection["qa_evidence"]
    pack = ROOT / selection["runtime_pack"]["manifest"]["path"]
    assert sha(pack.read_bytes()) == selection["runtime_pack"]["manifest"]["sha256"]
    manifest = load(pack)
    timing = contract["timeline"]
    assert manifest["scale"] == 4 and manifest["timeline"] == timing
    profiles = timing.get("once_timeline_frame_indices_by_cycle") or timing.get("timeline_frame_indices_by_cycle")
    sequence = profiles[cycle] if profiles else timing["timeline_frame_indices"]
    slots = contract["cycles"][cycle]["frame_indices"]
    native_fps, fps = timing["native_fps"][0], timing["target_fps"][0]
    assert timing["native_fps"] == [15, 1] and timing["target_fps"] == [30, 1]
    assert len(sequence) == 2 * len(slots), (resref, len(sequence), len(slots))
    stage = (ROOT / selection["run_descriptor"]["path"]).parent / "02-interpolation"
    assert load(stage / "manifest.json")["rgb_encoding"] == "premultiplied"

    source = ROOT / selection["source"]["path"]
    assert sha(source.read_bytes()).casefold() == selection["source"]["sha256"].casefold()
    data = base["read_bam"](source)
    original, colours, transparent = base["decode_bam"](data)
    alpha = base["native_palette_alpha"](data, transparent)
    vanilla = []
    for i in slots:
        pixels, x, y, _ = original[i]
        rgba = np.dstack((colours[pixels], alpha[pixels]))
        rgba[rgba[..., 3] == 0] = 0
        vanilla.append(trim(Image.fromarray(rgba), (x, y)))

    hd = []
    brightness = []
    for i in sequence:
        row = manifest["frames"][i]
        source = ROOT / row["source"]
        raw = (source if source.is_file() else pack.parent / row["asset"]).read_bytes()
        assert sha(raw) == row["sha256"].upper()
        w, h = row["physical_size_x4"]
        rgba = np.frombuffer(raw, np.uint8).reshape(h, w, 4).copy()
        brightness.append(int(rgba[::4, ::4, :3].sum()))
        a = rgba[..., 3:4].astype(np.uint16)
        rgba[..., :3] = np.minimum(255, (rgba[..., :3].astype(np.uint16)*255 + a//2) // np.maximum(a, 1))
        hd.append(trim(Image.fromarray(rgba), tuple(4*v for v in row["source_centre_x1"])))

    bounds = [(x*k, y*k, (x+im.width)*k, (y+im.height)*k)
              for k, frames in ((4, vanilla), (1, hd)) for row in frames if row
              for im, x, y in [row]]
    left, top = [math.floor(min(b[i] for b in bounds)/4)*4 - 20 for i in (0, 1)]
    right, bottom = [math.ceil(max(b[i] for b in bounds)/4)*4 + 20 for i in (2, 3)]
    size = max(right-left, bottom-top)
    origin = left - (size-right+left)//2, top - (size-bottom+top)//2
    return {
        "id": resref.lower(), "name": title, "size": size, "fps": fps, "nativeFps": native_fps,
        "poster": int(np.argmax(brightness)), "cycle": cycle, "run": selection["selected_run"],
        "vanilla": base["make_atlas"](vanilla, resref.lower()+"-vanilla", 4, origin, OUT/"assets"),
        "hd": base["make_atlas"](hd, resref.lower()+"-hd", 1, origin, OUT/"assets"),
    }


def card(spell):
    name = html.escape(spell["name"])
    return f"""<article id="{spell['id']}">
      <h2>{name}</h2>
      <div class="stage">
        <canvas width="1" height="1" role="img" aria-label="{name}, comparatif animé"></canvas>
        <span class="tag tag-before">Vanilla ×1 · {spell['nativeFps']} i/s</span>
        <span class="tag tag-after">HD ×4 · {spell['fps']} i/s</span>
        <div class="line" aria-hidden="true"><span>↔</span></div>
        <input type="range" min="0" max="100" value="50" aria-label="Séparation vanilla et HD, {name}">
      </div>
    </article>"""


def main():
    (OUT / "assets").mkdir(parents=True, exist_ok=True)
    assert len(SPELLS) == len({s[0] for s in SPELLS}) == 21
    spells = []
    for args in SPELLS:
        spell = make_spell(*args)
        spells.append(spell)
        print(spell["id"], len(spell["vanilla"]["frames"]), len(spell["hd"]["frames"]), flush=True)
    template = (HERE / "sorts-21.html").read_text(encoding="utf-8")
    (OUT / "index.html").write_text(
        template.replace("<!-- CARDS -->", "\n".join(map(card, spells)))
        .replace("/* DATA */", json.dumps(spells, ensure_ascii=False)), encoding="utf-8",
    )


if __name__ == "__main__":
    main()
