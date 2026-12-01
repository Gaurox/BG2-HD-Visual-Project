"""Reuse the Effects process clip at the top of the gallery's Effects filter."""
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = Path("G:/AI/bg2-hd-website")
SCRIPT = "assets/js/projectile-magique.js"


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    pages = {}
    for locale in ("", "fr", "de", "es", "ko", "pl"):
        path = SITE / locale / "gallery.html"
        page = path.read_bytes()
        assert b'id="projectile-magique-video"' not in page
        process = (SITE / locale / "effects.html").read_bytes()
        original = re.search(
            rb'<figure\b[^>]*id="projectile-magique-video"[^>]*>.*?</figure>', process, re.S
        )[0].replace(b"\r\n", b"\n")
        assert b"data-mirror" not in original
        mirror = (original.replace(b'id="projectile-magique-video"',
                                   b'id="projectile-magique-video" data-mirror', 1)
                  .replace(b"scroll-margin-top:6rem", b"margin-top:0;scroll-margin-top:6rem", 1)
                  .replace(b"<h3>", b'<h3 id="projectile-magique-titre">', 1))
        block = (b'        <section class="ingame-map-section" data-gallery-item data-category="effects" '
                 b'aria-labelledby="projectile-magique-titre">\n        ' + mirror
                 + b'\n        </section>\n\n')
        prefix = "../" if locale else ""
        dep = f'    <script src="{prefix}{SCRIPT}?v=mirror" defer></script>\n'.encode()
        first = page.index(b'id="effects-isolated"')
        insertion = page.rindex(b"\n", 0, first) + 1
        if b"\r\n" in page:
            block, dep = block.replace(b"\n", b"\r\n"), dep.replace(b"\n", b"\r\n")
        updated = (page[:insertion] + block + page[insertion:]).replace(b"</head>", dep + b"</head>", 1)
        assert updated.count(b"data-effect-id=") == page.count(b"data-effect-id=") == 21
        pages[path] = updated
    script = (HERE / "projectile-magique.js").read_bytes()
    (SITE / SCRIPT).write_bytes(script)
    for path, page in pages.items():
        path.write_bytes(page)
        assert path.read_bytes() == page
    print(f"{len(pages)} galleries, shared source and mirrored slider")


if __name__ == "__main__":
    main()
