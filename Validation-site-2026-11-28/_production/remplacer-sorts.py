"""Replace the five effects whose comparison was hard to read."""
import argparse
import html
import re
import runpy
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "sorts-remplacements"
SITE = Path("G:/AI/bg2-hd-website")
TARGET = SITE / "assets/comparisons/effects/isolated"
ARCHIVE = HERE.parent / "Test-Sorts-MP4/assets"
LOCALES = ("", "fr", "de", "es", "ko", "pl")

REPLACEMENTS = {
    "spicestm": ("SHEARTH", 0, (
        "Earth spirit · sparks", "Esprit de terre · éclats", "Erdgeist · Funken",
        "Espíritu de la tierra · destellos", "대지의 정령 · 불꽃", "Duch ziemi · iskry",
    )),
    "webbomb": ("SHWATER", 0, (
        "Water spirit · wave", "Esprit d’eau · vague", "Wassergeist · Welle",
        "Espíritu del agua · ola", "물의 정령 · 파도", "Duch wody · fala",
    )),
    "spunhblt": ("SPHANDAT", 0, (
        "Glowing hand", "Main lumineuse", "Leuchtende Hand",
        "Mano luminosa", "빛나는 손", "Świetlista dłoń",
    )),
    "spholywd": ("SPHEART", 0, (
        "Spectral heart", "Cœur spectral", "Geisterherz",
        "Corazón espectral", "유령의 심장", "Widmowe serce",
    )),
    "spwirbla": ("SPBRNHND", 4, (
        "Burning Hands", "Mains brûlantes", "Brennende Hände",
        "Manos ardientes", "불타는 손", "Płonące dłonie",
    )),
}


def build():
    atlas = runpy.run_path(str(HERE / "sorts-21.py"))["make_spell"]
    atlas.__globals__["OUT"] = OUT
    video = runpy.run_path(str(HERE / "sorts-mp4.py"))
    assets = OUT / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    background = video["make_background"]()
    for ref, cycle, names in REPLACEMENTS.values():
        spell = atlas(ref, cycle, names[1])
        clip = OUT / (ref.lower() + ".mp4")
        video["encode"](spell, background, clip, atlases=assets)
        print(ref, len(spell["vanilla"]["frames"]), len(spell["hd"]["frames"]), flush=True)


def replace_figure(page, id_, ref, name):
    pattern = re.compile(rb'<figure class="sprite-compare-card" data-effect-id="' +
                         re.escape(id_.encode()) + rb'">.*?</figure>', re.S)
    match = pattern.search(page)
    assert match, id_
    old = match[0]
    old_name = re.search(rb'<figcaption><strong>(.*?)</strong>', old)[1]
    assert old.count(old_name) == 3, (id_, old_name)
    updated = old.replace(id_.encode(), ref.lower().encode()).replace(
        old_name, html.escape(name).encode("utf-8")
    )
    return page[:match.start()] + updated + page[match.end():]


def apply():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    pages = {}
    for i, locale in enumerate(LOCALES):
        path = SITE / locale / "gallery.html"
        original = page = path.read_bytes()
        for old, (ref, _, names) in REPLACEMENTS.items():
            page = replace_figure(page, old, ref, names[i])
        assert page.count(b"data-effect-id=") == original.count(b"data-effect-id=") == 21
        pages[path] = page

    # Old clips are the identical off-site originals. Preserve them there.
    resolved = TARGET.resolve()
    assert resolved == SITE.resolve() / "assets/comparisons/effects/isolated"
    obsolete = []
    for old, (ref, _, _) in REPLACEMENTS.items():
        previous = TARGET / (old + ".mp4")
        assert previous.resolve().parent == resolved
        assert previous.read_bytes() == (ARCHIVE / previous.name).read_bytes()
        assert not git("ls-files", "--", previous.relative_to(SITE).as_posix())
        obsolete.append(previous)
        clip = OUT / (ref.lower() + ".mp4")
        target = TARGET / clip.name
        assert not target.exists()
        shutil.copyfile(clip, target)
        assert target.read_bytes() == clip.read_bytes()
    for path, page in pages.items():
        path.write_bytes(page)
        assert path.read_bytes() == page
    for clip in obsolete:
        clip.unlink()
    print(f"{len(REPLACEMENTS)} replacements in {len(pages)} galleries")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    (apply if parser.parse_args().apply else build)()
