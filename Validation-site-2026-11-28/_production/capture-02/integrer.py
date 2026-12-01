"""Replace only the second in-game map comparison in the local gallery."""
import html
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
WEB = SITE / "assets/comparisons/ingame/bg2ee/default/capture-02/web"
OLD = "bg2ee-default-capture-02-"
NEW = OLD + "v2-"
TEXT = {
    "": ("Creature sprites remain vanilla.", "HD",
         "Compare the stone floor and the lighting around the cages in the same framing.",
         "Slide to compare the original and HD versions of the second scene",
         "HD in-game view of the party by the illuminated cages"),
    "fr": ("Les sprites de créatures restent d’origine.", "HD",
           "Le même cadrage permet de comparer les dalles et les éclairages autour des cages.",
           "Faire glisser pour comparer les versions d’origine et HD de la deuxième scène",
           "Vue en jeu de la version HD du groupe près des cages éclairées"),
    "de": ("Kreaturen-Sprites bleiben Original.", "HD",
           "Der gleiche Bildausschnitt zeigt die Unterschiede am Steinboden und in der Beleuchtung der Käfige.",
           "Regler bewegen, um Original- und HD-Version der zweiten Szene zu vergleichen",
           "HD-Spielaufnahme der Gruppe neben den beleuchteten Käfigen"),
    "es": ("Los duendes de criaturas siguen siendo original.", "HD",
           "El mismo encuadre permite comparar las losas y la iluminación alrededor de las jaulas.",
           "Desliza para comparar las versiones original y HD de la segunda escena",
           "Captura de la versión HD del grupo junto a las jaulas iluminadas"),
    "ko": ("생물 스프라이트는 바닐라로 남아 있습니다.", "HD",
           "같은 화면 구도에서 바닥의 석판과 우리 주변의 조명을 비교할 수 있습니다.",
           "슬라이더를 움직여 두 번째 장면의 원본과 HD 버전을 비교하세요",
           "조명이 비치는 우리 옆에 선 일행의 HD 게임 화면"),
    "pl": ("Sprite’y stworzeń pozostają waniliowe.", "HD",
           "Identyczny kadr pozwala porównać kamienną posadzkę i oświetlenie wokół klatek.",
           "Przesuń suwak, aby porównać oryginalną i HD wersję drugiej sceny",
           "Ujęcie HD drużyny przy oświetlonych klatkach"),
}


def updated_page(original, locale):
    intro_end, hd, copy, slider, alt = map(html.escape, TEXT[locale])
    first = original.index(OLD + "x4.webp")
    start = original.rindex('<article class="ingame-comparison-card">', 0, first)
    stop = original.index("</article>", first)
    block = original[start:stop]
    for old, new in (("x4", "hd"), ("vanilla", "vanilla")):
        assert block.count(OLD + old + ".webp") == 1
        block = block.replace(OLD + old + ".webp", NEW + new + ".webp")
    block = block.replace('<article class=', '<article id="capture-02" class=', 1)
    block = re.sub(r'(<img class="compare-after"[^>]+alt=")[^"]*(")',
                   lambda m: m[1] + alt + m[2], block, count=1)
    block = re.sub(r'(<span class="compare-label compare-label-after">)[^<]*(</span>)',
                   lambda m: m[1] + hd + m[2], block, count=1)
    block = re.sub(r'(<input class="compare-range"[^>]+aria-label=")[^"]*(")',
                   lambda m: m[1] + slider + m[2], block, count=1)
    block, replaced = re.subn(r'(class="ingame-comparison-copy"[^\n]*?</h3>)<p>[^<]*</p><p class="comparison-note">[^<]*</p>',
                              lambda m: m[1] + f"<p>{copy}</p>", block)
    if replaced != 1:
        raise ValueError(f"Légende introuvable pour {locale}")
    intro_start = original.index('id="ingame-map-comparisons-title"')
    intro_stop = original.index("</p>", intro_start)
    intro = original[intro_start:intro_stop]
    if not intro.endswith(" " + intro_end):
        raise ValueError(f"Texte de section présumé introuvable pour {locale}")
    return (original[:intro_start] + intro.removesuffix(" " + intro_end) +
            original[intro_stop:start] + block + original[stop:])


def main():
    git = lambda *args: subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != SITE.resolve():
        raise ValueError("Checkout inattendu")
    if git("remote", "get-url", "origin") != "https://github.com/Gaurox/bg2-hd-website.git":
        raise ValueError("Dépôt distant inattendu")
    changes = {}
    for lang in TEXT:
        path = SITE / lang / "gallery.html"
        old = path.read_bytes().decode("utf-8")
        new = updated_page(old, lang)
        assert new.count(NEW) == 2 and new.count("data-sprite-atlas=") == old.count("data-sprite-atlas=")
        changes[path] = new.encode("utf-8")
    for side in ("vanilla", "hd"):
        file = NEW + side + ".webp"
        with Image.open(HERE / file) as im:
            assert im.size == (2560, 1369)
            im.load()
        shutil.copyfile(HERE / file, WEB / file)
        assert (WEB / file).read_bytes() == (HERE / file).read_bytes()
    for path, content in changes.items():
        path.write_bytes(content)
        assert path.read_bytes() == content
    print(f"{len(changes)} galeries, 2 WebP sans perte")


if __name__ == "__main__":
    main()
