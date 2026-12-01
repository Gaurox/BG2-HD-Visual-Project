"""Replace the third local gallery card with a single phase-aligned video track."""
import html
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
ASSET = Path("assets/comparisons/ingame/bg2ee/default/capture-03/web/ar0603-cylinder-loop.mp4")
SCRIPT = Path("assets/js/paired-loop.js")
OLD = "bg2ee-default-capture-03-x4.webp"
TEXT = {
    "": ("Rotating cylinder", "One rotation cycle. The slider reveals the same phase in both versions.",
         "Vanilla", "Compare the vanilla and HD rotation", "Pause", "Play", "Video unavailable"),
    "fr": ("Cylindre rotatif", "Un cycle de rotation. Le curseur montre la même phase dans les deux versions.",
           "Vanilla", "Comparer la rotation du cylindre en vanilla et en HD", "Pause", "Lire", "Vidéo indisponible"),
    "de": ("Rotierender Zylinder", "Ein Rotationszyklus. Der Regler zeigt in beiden Versionen dieselbe Phase.",
           "Original", "Rotation im Original und in HD vergleichen", "Pause", "Abspielen", "Video nicht verfügbar"),
    "es": ("Cilindro giratorio", "Un ciclo de rotación. El control muestra la misma fase en ambas versiones.",
           "Original", "Comparar la rotación en la versión original y en HD", "Pausar", "Reproducir", "Vídeo no disponible"),
    "ko": ("회전 원통", "회전 한 주기 동안 슬라이더 양쪽에서 같은 위상을 볼 수 있습니다.",
           "원본", "원본과 HD의 회전 비교", "일시 정지", "재생", "동영상을 불러올 수 없습니다"),
    "pl": ("Obracający się cylinder", "Jeden cykl obrotu. Suwak pokazuje tę samą fazę w obu wersjach.",
           "Oryginał", "Porównaj obrót w oryginale i w HD", "Pauza", "Odtwórz", "Film niedostępny"),
}


def update_page(page, locale):
    title, copy, vanilla, slider, pause, play, error = map(html.escape, TEXT[locale])
    prefix = "../" if locale else ""
    fps = {"fr": "30 i/s", "ko": "30fps", "pl": "30 kl./s"}.get(locale, "30 fps")
    first = page.index(OLD)
    start = page.rindex('<article class="ingame-comparison-card">', 0, first)
    stop = page.index("</article>", first) + len("</article>")
    card = f"""<article id="capture-03" class="ingame-comparison-card">
              <div class="compare-frame compare-frame-gallery" data-compare data-paired-loop style="--compare-position: 52%; --compare-aspect: 1170 / 900">
                <video muted loop playsinline preload="none" aria-hidden="true" style="position:absolute;width:1px;height:1px;opacity:0;pointer-events:none">
                  <source src="{prefix}{ASSET.as_posix()}" type="video/mp4">
                </video>
                <canvas width="1170" height="900" role="img" aria-label="{title}" style="display:block;width:100%;height:100%"></canvas>
                <div class="compare-line" aria-hidden="true"><span>↔</span></div>
                <span class="compare-label compare-label-before">{vanilla}</span><span class="compare-label compare-label-after">HD</span>
                <input class="compare-range" type="range" min="0" max="100" value="52" aria-label="{slider}">
              </div>
              <div class="ingame-comparison-copy">
                <span>AR0603 · {fps}</span><h3>{title}</h3><p>{copy}</p>
                <button type="button" data-loop-toggle data-pause-label="{pause}" data-play-label="{play}" data-error-label="{error}">{pause}</button>
              </div>
            </article>"""
    updated = page[:start] + card + page[stop:]
    deps = f'    <script src="{prefix}{SCRIPT.as_posix()}" defer></script>\n'
    return updated.replace("</head>", deps + "</head>", 1)


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    pages = {}
    for locale in TEXT:
        path = SITE / locale / "gallery.html"
        original = path.read_bytes().decode("utf-8")
        updated = update_page(original.replace("\r\n", "\n"), locale)
        assert updated.count("data-paired-loop") == 1 and OLD not in updated and ASSET.name in updated
        assert all(updated.count(key) == original.count(key) for key in ("data-sprite-atlas=", 'id="capture-01"', 'id="capture-02"'))
        pages[path] = (updated.replace("\n", "\r\n") if "\r\n" in original else updated).encode("utf-8")
    for path in (ASSET, SCRIPT):
        source = HERE / path.name
        shutil.copyfile(source, SITE / path)
        assert (SITE / path).read_bytes() == source.read_bytes()
    for path, content in pages.items():
        path.write_bytes(content)
        assert path.read_bytes() == content
    print("6 galleries, 1 paired MP4")


if __name__ == "__main__":
    main()
