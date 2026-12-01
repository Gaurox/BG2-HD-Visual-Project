"""Install the reviewed 21-effect board into the six local gallery pages."""
import hashlib
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "Sorts-21"
COMPACT = HERE / "effects-compact"
SITE = Path("G:/AI/bg2-hd-website")
ASSETS = Path("assets/comparisons/effects/isolated")
SCRIPT = Path("assets/js/effects-isolated.js")
STYLE = Path("assets/css/effects-isolated.css")

WORDS = {
    "": ("Isolated spell effects", "Original", "fps", "Compare the original and HD versions of ", "Animation unavailable."),
    "fr": ("Effets de sorts isolés", "Vanilla", "i/s", "Comparer le rendu vanilla et HD de ", "Animation indisponible."),
    "de": ("Isolierte Zaubereffekte", "Original", "fps", "Original- und HD-Version vergleichen — ", "Animation nicht verfügbar."),
    "es": ("Efectos de hechizos aislados", "Original", "fps", "Comparar el original y la versión HD de ", "Animación no disponible."),
    "ko": ("개별 주문 효과", "원본", "fps", "원본과 HD 비교 — ", "애니메이션을 불러올 수 없습니다."),
    "pl": ("Izolowane efekty zaklęć", "Oryginał", "kl./s", "Porównaj oryginał i HD — ", "Animacja niedostępna."),
}

# The French names and asset order are inherited from the reviewed board.
NAMES = {
    "": "Fireball · explosion|Lightning Bolt|Ice Storm|Cone of Cold|Chromatic Orb|Stinking Cloud|Prismatic Vortex|Fear · spectral face|Web|Entangle|Holy Might|Unholy Bolt|Holy Word|Death · spectral figure|Healing energy|Enchanted Armor|Mirror Image|Project Image|Raise Dead|Stoneskin|Whirlwind of Blades",
    "de": "Feuerball · Explosion|Blitzstrahl|Eissturm|Kältekegel|Chromatische Kugel|Stinkende Wolke|Prismatischer Wirbel|Furcht · Geistergesicht|Spinnennetz|Verstricken|Heilige Macht|Unheiliger Blitz|Heiliges Wort|Tod · Geistergestalt|Heilenergie|Verzauberte Rüstung|Spiegelbild|Trugbild|Tote erwecken|Steinhaut|Klingenwirbel",
    "es": "Bola de fuego · explosión|Relámpago|Tormenta de hielo|Cono de frío|Orbe cromático|Nube apestosa|Vórtice prismático|Terror · rostro espectral|Telaraña|Enmarañar|Poder divino|Rayo impío|Palabra sagrada|Muerte · figura espectral|Energía curativa|Armadura encantada|Imagen múltiple|Proyectar imagen|Alzar a los muertos|Piel de piedra|Torbellino de cuchillas",
    "ko": "화염구 · 폭발|번개 화살|얼음 폭풍|냉기 원뿔|색채 구체|악취 구름|무지갯빛 소용돌이|공포 · 유령의 얼굴|거미줄|휘감기|신성한 힘|불경한 번개|신성한 말씀|죽음 · 유령의 형상|치유 에너지|마법 갑옷|거울 이미지|환영 투사|죽은 자 되살리기|돌가죽|칼날 소용돌이",
    "pl": "Kula ognia · eksplozja|Błyskawica|Burza lodowa|Stożek zimna|Chromatyczna kula|Śmierdząca chmura|Pryzmatyczny wir|Strach · widmowa twarz|Pajęczyna|Oplątanie|Boska moc|Nieświęta błyskawica|Święte słowo|Śmierć · widmowa postać|Energia lecznicza|Zaklęty pancerz|Lustrzane odbicie|Projekcja obrazu|Wskrzeszenie|Kamienna skóra|Wir ostrzy",
}

CSS = """.effect-isolated-stage canvas { position: absolute; z-index: 2; inset: 0; width: 100%; height: 100%; image-rendering: pixelated; }
.effect-isolated-stage .effect-layer-hd { clip-path: inset(0 0 0 var(--compare-position)); }
.effect-isolated-stage .effect-layer-vanilla { clip-path: inset(0 calc(100% - var(--compare-position)) 0 0); }
.effect-isolated-stage .compare-range { touch-action: pan-y; }
.effect-isolated-stage:focus-within { outline: 2px solid var(--gold-bright); outline-offset: -2px; }
.effect-isolated-stage .compare-label { top: .65rem; bottom: auto; }
.effect-isolated-stage .compare-label-before { left: .65rem; }
.effect-isolated-stage .compare-label-after { right: .65rem; }
.effect-isolated-stage .asset-error { position: absolute; z-index: 6; inset: 62% .75rem auto; text-align: center; }
#effects-isolated { scroll-margin-top: 6rem; }
"""


def card(spell, name, original, fps, slider):
    name = html.escape(name)
    return f"""            <figure class="sprite-compare-card" data-effect-id="{spell['id']}">
              <div class="compare-frame sprite-stage-backdrop effect-isolated-stage" style="--compare-position: 50%; --compare-aspect: 1">
                <canvas width="1" height="1" role="img" aria-label="{name}"></canvas>
                <div class="compare-line" aria-hidden="true"><span>↔</span></div>
                <span class="compare-label compare-label-before">{original} ×1 · {spell['nativeFps']} {fps}</span><span class="compare-label compare-label-after">HD ×4 · {spell['fps']} {fps}</span>
                <input class="compare-range" type="range" min="0" max="100" value="50" aria-label="{slider}{name}">
              </div>
              <figcaption><strong>{name}</strong></figcaption>
            </figure>"""


def update_page(page, locale, spells):
    section, original, fps, slider, error = map(html.escape, WORDS[locale])
    names = [s["name"] for s in spells] if locale == "fr" else NAMES[locale].split("|")
    assert len(names) == len(spells)
    cards = "\n".join(card(s, name, original, fps, slider) for s, name in zip(spells, names))
    section_html = f"""        <section class="ingame-map-section" id="effects-isolated" data-gallery-item data-category="effects" data-effect-error="{error}" aria-labelledby="effects-isolated-title">
          <div class="ingame-map-heading">
            <h2 id="effects-isolated-title">{section}</h2>
          </div>
          <div class="sprite-compare-grid">
{cards}
          </div>
        </section>

"""
    title = page.index('aria-labelledby="spell-effect-upscale-title"')
    start = page.rindex("\n", 0, title) + 1
    prefix = "../" if locale else ""
    head = (f'    <link rel="stylesheet" href="{prefix}{STYLE.as_posix()}">\n'
            f'    <script src="{prefix}{SCRIPT.as_posix()}" defer></script>\n')
    return (page[:start] + section_html + page[start:]).replace("</head>", head + "</head>", 1)


def make_script(spells):
    template = (HERE / "effects-isolated.js").read_text(encoding="utf-8")
    return template.replace("/* DATA */", json.dumps(spells, separators=(",", ":")))


def add_compact(spells):
    variants = json.loads((COMPACT / "atlas.json").read_text(encoding="utf-8"))
    for spell in spells:
        if spell["id"] in variants:
            spell["compactHd"] = variants[spell["id"]]
    images = []
    for variant in variants.values():
        image = COMPACT / variant["image"]
        assert hashlib.sha256(image.read_bytes()).hexdigest().upper() == variant["sha256"]
        images.append(image)
    return images


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    board = (BOARD / "index.html").read_text(encoding="utf-8")
    spells = json.loads(re.search(r"^const gallery = (.+);$", board, re.M).group(1))
    assert len(spells) == 21
    images = []
    for s in spells:
        for side in ("vanilla", "hd"):
            entry = s[side]
            image = BOARD / "assets" / entry["image"]
            assert hashlib.sha256(image.read_bytes()).hexdigest().upper() == entry["sha256"]
            images.append(image)
    assert len(set(images)) == 42
    images.extend(add_compact(spells))
    script = make_script(spells)
    pages = {}
    for locale in WORDS:
        path = SITE / locale / "gallery.html"
        original = path.read_bytes().decode("utf-8")
        assert 'id="effects-isolated"' not in original
        new = update_page(original.replace("\r\n", "\n"), locale, spells)
        assert new.count("data-effect-id=") == 21
        assert all(new.count(key) == original.count(key) for key in
                   ("data-sprite-atlas=", 'id="capture-01"', 'id="capture-02"', 'id="capture-03"'))
        pages[path] = (new.replace("\n", "\r\n") if "\r\n" in original else new).encode("utf-8")
    (SITE / ASSETS).mkdir(parents=True, exist_ok=True)
    for image in images:
        target = SITE / ASSETS / image.name
        shutil.copyfile(image, target)
        assert image.read_bytes() == target.read_bytes()
    (SITE / SCRIPT).write_text(script, encoding="utf-8")
    (SITE / STYLE).write_text(CSS, encoding="utf-8")
    for path, content in pages.items():
        path.write_bytes(content)
        assert path.read_bytes() == content
    print(f"{len(pages)} galeries, {len(spells)} comparatifs, {len(images)} atlas")


if __name__ == "__main__":
    main()
