"""Add the synchronized gameplay comparison to the six local Effects pages."""
import html
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
VIDEO = "assets/videos/effects-process/projectile-magique-comparatif.mp4"
SCRIPT = "assets/js/projectile-magique.js"
ID = "projectile-magique-video"
TEXT = {
    "": ("Magic Missile in game", "From the start of casting to the end of the effect on the target.",
         "Vanilla", "Compare Magic Missile in vanilla and HD", "Replay", "Video unavailable", "59.94 fps"),
    "fr": ("Projectile magique en jeu", "Du début de l’incantation à la disparition de l’effet sur la cible.",
           "Vanilla", "Comparer Projectile magique en vanilla et en HD", "Rejouer", "Vidéo indisponible", "59,94 i/s"),
    "de": ("Magisches Geschoss im Spiel", "Vom Beginn des Zaubers bis zum Abklingen des Effekts am Ziel.",
           "Original", "Magisches Geschoss im Original und in HD vergleichen", "Erneut abspielen", "Video nicht verfügbar", "59,94 fps"),
    "es": ("Proyectil mágico en el juego", "Desde el inicio del conjuro hasta que desaparece el efecto sobre el objetivo.",
           "Original", "Comparar Proyectil mágico en la versión original y en HD", "Volver a reproducir", "Vídeo no disponible", "59,94 fps"),
    "ko": ("게임 속 마법 화살", "시전 시작부터 대상에게 나타난 효과가 사라질 때까지 비교합니다.",
           "원본", "마법 화살의 원본과 HD 비교", "다시 재생", "동영상을 불러올 수 없습니다", "59.94fps"),
    "pl": ("Magiczny pocisk w grze", "Od rozpoczęcia inkantacji do zaniku efektu na celu.",
           "Oryginał", "Porównaj Magiczny pocisk w oryginale i w HD", "Odtwórz ponownie", "Film niedostępny", "59,94 kl./s"),
}


def update(page, lang):
    prefix = "../" if lang else ""
    title, caption, vanilla, slider, replay, error, fps = map(html.escape, TEXT[lang])
    first = page.index(b'<section class="effect-ingame-section')
    last = page.index(b"</section>", first)
    figure = f"""
        <figure class="effect-ingame-comparison" id="{ID}" style="scroll-margin-top:6rem">
          <h3>{title}</h3>
          <div class="compare-frame effect-ingame-compare" data-compare style="--compare-position:50%;--compare-aspect:16 / 9">
            <video data-src="{prefix}{VIDEO}" muted playsinline preload="auto" aria-hidden="true"
                   style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none"></video>
            <canvas width="2560" height="1440" role="img" aria-label="{title}" style="display:block;width:100%;height:100%"></canvas>
            <div class="compare-line" aria-hidden="true"><span>↔</span></div>
            <span class="compare-label compare-label-before">{vanilla}</span>
            <span class="compare-label compare-label-after">HD</span>
            <input class="compare-range" type="range" min="0" max="100" value="50" aria-label="{slider}" style="touch-action:pan-y">
          </div>
          <figcaption>{caption} · {fps}</figcaption>
          <button class="button button-secondary" type="button" data-error="{error}">{replay}</button>
        </figure>
      """
    dependency = f'<script src="{prefix}{SCRIPT}" defer></script>'.encode()
    updated = page[:last] + figure.encode("utf-8") + page[last:]
    assert updated.count(b"</head>") == 1 and updated.count(ID.encode()) == 1
    return updated.replace(b"</head>", dependency + b"\n</head>", 1)


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    changes = {}
    for lang in TEXT:
        path = SITE / lang / "effects.html"
        changes[path] = update(path.read_bytes(), lang)
    for name in (VIDEO, SCRIPT):
        target = SITE / name
        source = HERE / target.name
        assert not target.exists(), target
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        assert target.read_bytes() == source.read_bytes()
    for path, page in changes.items():
        path.write_bytes(page)
        assert path.read_bytes() == page
    print(f"{len(changes)} Effects pages, one paired MP4")


if __name__ == "__main__":
    main()
