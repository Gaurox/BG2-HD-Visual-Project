"""Replace the isolated sprite previews in the six local gallery pages."""
import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
URL = "https://github.com/Gaurox/bg2-hd-website.git"
ASSETS = Path("assets/comparisons/sprites/idle-q3m-x2")
TITLE_ID = "creature-sprite-comparisons-title"
LOCALES = {
    "": (
        "Compare the original sprites and Q3m ×2 through the same idle loop. Drag the slider to inspect the same moment on both sides.",
        "Firkraag · red dragon in profile", "Vanilla ×1", "Compare the original and Q3m ×2 — ",
        "Pause animations", "Play animations", "Animation unavailable.",
    ),
    "fr": (
        "Comparez les sprites d’origine et le rendu Q3m ×2 dans la même boucle d’attente. Le curseur révèle le même instant des deux côtés.",
        "Firkraag · dragon rouge de profil", "Original ×1", "Comparer l’original et le rendu Q3m ×2 — ",
        "Mettre les animations en pause", "Lire les animations", "Animation indisponible.",
    ),
    "de": (
        "Die Original-Sprites und Q3m ×2 zeigen dieselbe Leerlaufanimation. Mit dem Regler lässt sich auf beiden Seiten derselbe Moment vergleichen.",
        "Firkraag · roter Drache im Profil", "Original ×1", "Original und Q3m ×2 vergleichen — ",
        "Animationen anhalten", "Animationen abspielen", "Animation nicht verfügbar.",
    ),
    "es": (
        "Compara los sprites originales y Q3m ×2 en el mismo ciclo de reposo. Desliza el control para ver el mismo instante a ambos lados.",
        "Firkraag · dragón rojo de perfil", "Original ×1", "Comparar el original y Q3m ×2 — ",
        "Pausar animaciones", "Reproducir animaciones", "Animación no disponible.",
    ),
    "ko": (
        "같은 대기 애니메이션에서 원본 스프라이트와 Q3m ×2를 비교할 수 있습니다. 슬라이더를 움직이면 양쪽에서 같은 순간을 볼 수 있습니다.",
        "피르크라그 · 레드 드래곤 측면", "원본 ×1", "원본과 Q3m ×2 비교 — ",
        "애니메이션 일시 정지", "애니메이션 재생", "애니메이션을 불러올 수 없습니다.",
    ),
    "pl": (
        "Porównaj oryginalne sprite’y i Q3m ×2 w tej samej pętli spoczynkowej. Przesuń suwak, aby zobaczyć tę samą chwilę po obu stronach.",
        "Firkraag · czerwony smok z profilu", "Oryginał ×1", "Porównaj oryginał i Q3m ×2 — ",
        "Wstrzymaj animacje", "Odtwórz animacje", "Animacja niedostępna.",
    ),
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(SITE), *args], encoding="utf-8").strip()


def existing_names(section, poses):
    names = {}
    for pose in poses:
        image = pose["vanilla"]["fichier"].split("/")[-1]
        choices = [figure for figure in re.findall(r"<figure\b.*?</figure>", section, re.S)
                   if image in figure]
        if len(choices) != 1:
            raise ValueError(f"Aperçu attendu exactement une fois : {image}")
        names[pose["pose"]] = html.unescape(re.search(r"<strong>(.*?)</strong>", choices[0]).group(1))
    return names


def figure(entry, name, prefix, original, compare, dragon=False):
    width, height = entry["width"], entry["height"]
    aspect = f"{width} / {height}" if dragon else "3 / 4"
    slots = ",".join(map(str, entry["frames"]))
    name = html.escape(name)
    file = Path(entry["atlas"]).name
    stage = "compare-frame compare-frame-sprite sprite-stage-backdrop sprite-idle-frame"
    attrs = ' id="firkraag" class="sprite-compare-card sprite-idle-card-wide"' if dragon else ' class="sprite-compare-card"'
    return f"""            <figure{attrs}>
              <div class="{stage}" data-compare data-sprite-atlas="{prefix}{ASSETS.as_posix()}/{file}" data-sprite-columns="{entry['columns']}" data-sprite-slots="{slots}" style="--compare-position: 50%; --compare-aspect: {aspect}">
                <canvas class="compare-after" width="{width}" height="{height}" aria-hidden="true"></canvas>
                <div class="compare-before" aria-hidden="true"><canvas width="{width}" height="{height}"></canvas></div>
                <div class="compare-line" aria-hidden="true"><span>↔</span></div>
                <span class="compare-label compare-label-before">{html.escape(original)}</span><span class="compare-label compare-label-after">Q3m ×2</span>
                <input class="compare-range" type="range" min="0" max="100" value="50" aria-label="{html.escape(compare)}{name}">
              </div>
              <figcaption><strong>{name}</strong></figcaption>
            </figure>"""


def update_page(source, lang, data, poses):
    first = source.rindex("<section", 0, source.index(f'aria-labelledby="{TITLE_ID}"'))
    last = source.index("</section>", first)
    old = source[first:last]
    names = existing_names(old, poses)
    intro, dragon, original, label, pause, play, error = LOCALES[lang]
    prefix = "../" if lang else ""
    header = old[:old.index("          <figure")]
    header, changed = re.subn(r"(?m)^( +)<p>.+</p>$",
                              lambda m: f"{m[1]}<p>{html.escape(intro)}</p>", header)
    if changed != 1:
        raise ValueError(f"Introduction introuvable pour {lang}")
    header = header.replace(" data-gallery-item",
                            f' id="sprite-idle" data-sprite-idle data-sprite-fps="{data["fps"]}"'
                            f' data-sprite-error="{html.escape(error)}" data-gallery-item', 1)
    cards = []
    for entry in data["sprites"]:
        is_dragon = entry["id"] == "dragon-rouge"
        name = dragon if is_dragon else names[entry["id"]]
        cards.append(figure(entry, name, prefix, original, label, is_dragon))
    new = (header +
           f'          <div class="sprite-idle-toolbar"><button type="button" data-sprite-playback data-pause-label="{html.escape(pause)}" data-play-label="{html.escape(play)}">{html.escape(pause)}</button></div>\n'
           '          <div class="sprite-compare-grid">\n' + "\n".join(cards) +
           "\n          </div>\n        ")
    deps = (f'    <link rel="stylesheet" href="{prefix}assets/css/sprite-idle.css">\n'
            f'    <script src="{prefix}assets/js/sprite-idle.js" defer></script>\n')
    return (source[:first] + new + source[last:]).replace("</head>", deps + "</head>", 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != SITE.resolve() or git("remote", "get-url", "origin") != URL:
        raise ValueError("Checkout site inattendu")
    status = git("status", "--short")
    if status:
        raise ValueError(f"Le checkout a changé depuis le contrôle initial :\n{status}")
    data = json.loads((HERE / "cycles.json").read_text(encoding="utf-8"))
    manifest = HERE.parents[1] / "Sprites-prets-site/remplacements.json"
    poses = json.loads(manifest.read_text(encoding="utf-8"))["poses"]
    filenames = {}
    for entry in data["sprites"]:
        path = HERE / entry["atlas"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Média inattendu : {path}")
        filenames[path] = SITE / ASSETS / path.name
    changes = {}
    for lang in LOCALES:
        path = SITE / lang / "gallery.html"
        original = path.read_bytes().decode("utf-8")
        normalized = original.replace("\r\n", "\n")
        updated = update_page(normalized, lang, data, poses)
        if updated.count("data-sprite-atlas=") != 19 or "x2-nearest/pose-01/web/" in updated:
            raise ValueError(f"Remplacement incomplet : {path}")
        changes[path] = updated.replace("\n", "\r\n") if "\r\n" in original else updated
    if args.apply:
        for source, dest in filenames.items():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
        shutil.copyfile(HERE / "sprite-idle.css", SITE / "assets/css/sprite-idle.css")
        shutil.copyfile(HERE / "sprite-idle.js", SITE / "assets/js/sprite-idle.js")
        for path, updated in changes.items():
            path.write_bytes(updated.encode("utf-8"))
    for path in changes:
        print(f"{path.relative_to(SITE)}: {len(filenames)} comparatifs")


if __name__ == "__main__":
    main()
