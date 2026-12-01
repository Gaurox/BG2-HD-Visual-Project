"""Publish the aligned Steam screenshots to the first local gallery comparison."""
import html
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
STEAM = Path("E:/Steam/userdata/5536307/760/remote/257350/screenshots")
SITE = Path("G:/AI/bg2-hd-website")
WEB = Path("assets/comparisons/ingame/bg2ee/default/capture-01/web")
BASENAME = "bg2ee-default-capture-01-"
SIZE = (2558, 1368)
SOURCES = {
    "hd": ("20261128140046_1.jpg", (0, 0)),
    "vanilla": ("20261128140102_1.jpg", (2, 2)),
}
CAPTIONS = {
    "": ("Compare the engravings on the stone floor and the detail on the columns.",
         "HD in-game view of the engraved stone floor and columns",
         "Slide to compare the original and HD versions"),
    "fr": ("Comparez les motifs gravés dans le sol et les reliefs des colonnes.",
           "Vue en jeu HD du sol gravé et des colonnes",
           "Faire glisser pour comparer les versions d’origine et HD"),
    "de": ("Vergleiche die Gravuren im Steinboden und die Reliefs an den Säulen.",
           "HD-Spielaufnahme des gravierten Bodens und der Säulen",
           "Original- und HD-Version mit dem Regler vergleichen"),
    "es": ("Compara los motivos grabados en el suelo y los relieves de las columnas.",
           "Captura del suelo grabado y las columnas en HD",
           "Desliza para comparar las versiones original y HD"),
    "ko": ("바닥의 새겨진 무늬와 기둥의 부조를 비교해 보세요.",
           "바닥의 무늬와 기둥이 보이는 HD 게임 화면",
           "슬라이더를 움직여 원본과 HD 버전을 비교하세요"),
    "pl": ("Porównaj wzory wyryte w posadzce i reliefy na kolumnach.",
           "Ujęcie HD zdobionej posadzki i kolumn",
           "Przesuń suwak, aby porównać oryginał i wersję HD"),
}


def asset_name(side):
    return BASENAME + "v2-" + side + ".webp"


def build_assets():
    files = []
    for side, (filename, (x, y)) in SOURCES.items():
        with Image.open(STEAM / filename) as source:
            width, height = SIZE
            assert x + width <= source.width and y + height <= source.height
            crop = source.convert("RGB").crop((x, y, x + width, y + height))
        out = HERE / asset_name(side)
        crop.save(out, "WEBP", lossless=True, method=6)
        with Image.open(out) as image:
            assert image.size == SIZE and ImageChops.difference(crop, image.convert("RGB")).getbbox() is None
        files.append(out)
    return files


def update_page(page, locale):
    copy, alt, slider = map(html.escape, CAPTIONS[locale])
    first = page.index(BASENAME + "x4.webp")
    start = page.rindex('<article class="ingame-comparison-card">', 0, first)
    stop = page.index("</article>", first)
    card = page[start:stop].replace('<article class=', '<article id="capture-01" class=', 1)
    for old, new in (("x4", "hd"), ("vanilla", "vanilla")):
        card = card.replace(BASENAME + old + ".webp", asset_name(new), 1)
    for old, new, count in (
        ("2560 / 1369", "2558 / 1368", 1),
        ('width="2560" height="1369"', 'width="2558" height="1368"', 2),
        ("2560 × 1369", "2558 × 1368", 1),
    ):
        assert card.count(old) == count, (locale, old)
        card = card.replace(old, new)
    for pattern, value in (
        (r'(<img class="compare-after"[^>]+alt=")[^"]*(")', alt),
        (r'(<span class="compare-label compare-label-after">)[^<]*(</span>)', "HD"),
        (r'(<input class="compare-range"[^>]+aria-label=")[^"]*(")', slider),
    ):
        card, count = re.subn(pattern, lambda m: m[1] + value + m[2], card)
        assert count == 1, (locale, pattern)
    card, count = re.subn(
        r'(class="ingame-comparison-copy"[^\n]*?</h3>)<p>[^<]*</p><p class="comparison-note">[^<]*</p>',
        lambda m: m[1] + f"<p>{copy}</p>", card,
    )
    assert count == 1 and all(card.count(asset_name(side)) == 1 for side in SOURCES), locale
    return page[:start] + card + page[stop:]


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    pages = {}
    for locale in CAPTIONS:
        path = SITE / locale / "gallery.html"
        pages[path] = update_page(path.read_bytes().decode("utf-8"), locale).encode("utf-8")
    for asset in build_assets():
        dest = SITE / WEB / asset.name
        shutil.copyfile(asset, dest)
        assert dest.read_bytes() == asset.read_bytes()
    for path, content in pages.items():
        path.write_bytes(content)
        assert path.read_bytes() == content
    print(f"{len(pages)} galleries, {SIZE[0]}x{SIZE[1]}, vanilla and HD lossless WebP")


if __name__ == "__main__":
    main()
