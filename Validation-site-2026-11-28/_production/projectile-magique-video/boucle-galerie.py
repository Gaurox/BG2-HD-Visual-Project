"""Loop the gallery comparison and add the projectile-motion caption."""
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
CAPTIONS = {
    "": "The engine patch raises displayed projectile motion from 15 to 60 fps.",
    "fr": "Le patch moteur fait passer le déplacement affiché des projectiles de 15 à 60 i/s.",
    "de": "Der Engine-Patch erhöht die Darstellung der Geschossbewegung von 15 auf 60 fps.",
    "es": "El parche del motor eleva la fluidez del movimiento de los proyectiles de 15 a 60 fps.",
    "ko": "엔진 패치로 투사체의 화면상 이동이 15fps에서 60fps로 향상됩니다.",
    "pl": "Modyfikacja silnika zwiększa płynność wyświetlanego ruchu pocisków z 15 do 60 kl./s.",
}


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    pages = {}
    for locale, note in CAPTIONS.items():
        path = SITE / locale / "gallery.html"
        page = path.read_bytes()
        figure = re.search(rb'<figure[^>]*id="projectile-magique-video" data-mirror.*?</figure>',
                           page, re.S)
        assert figure
        block = figure[0]
        assert block.count(b"muted playsinline") == 1 and b"<button" in block
        block = block.replace(b"muted playsinline", b"muted loop playsinline", 1)
        block = block.replace(b"</figcaption>", b"<br>" + note.encode("utf-8") + b"</figcaption>", 1)
        block, count = re.subn(
            rb'<button [^>]*data-error="([^"]+)">[^<]+</button>',
            rb'<span role="status" data-video-error hidden>\1</span>', block,
        )
        assert count == 1 and b"<button" not in block
        updated = page[:figure.start()] + block + page[figure.end():]
        assert updated.count(b"projectile-magique.js?v=mirror") == 1
        pages[path] = updated.replace(b"projectile-magique.js?v=mirror", b"projectile-magique.js?v=loop")
    (SITE / "assets/js/projectile-magique.js").write_bytes((HERE / "projectile-magique.js").read_bytes())
    for path, updated in pages.items():
        path.write_bytes(updated)
        assert path.read_bytes() == updated
    print(f"{len(pages)} gallery pages updated")


if __name__ == "__main__":
    main()
