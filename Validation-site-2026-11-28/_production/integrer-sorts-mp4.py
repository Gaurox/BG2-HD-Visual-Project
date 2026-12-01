"""Switch the isolated effects in the six local galleries to the reviewed MP4 player."""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
BOARD = HERE.parent / "Test-Sorts-MP4"
SITE = Path("G:/AI/bg2-hd-website")
CLIPS = Path("assets/comparisons/effects/isolated")
SCRIPT = Path("assets/js/effects-isolated.js")
STYLE = Path("assets/css/effects-isolated.css")
ARCHIVES = (BOARD / "assets", HERE.parent / "Sorts-21/assets", HERE / "effects-compact")


def media_script():
    script = (BOARD / "mp4.js").read_text(encoding="utf-8")
    selector = "const section = document.querySelector('#effects-isolated');"
    assert script.count(selector) == 1
    script = script.replace(selector, selector + "\nif (!section) return;\n"
                            "const clipRoot = new URL('../comparisons/effects/isolated/', document.currentScript.src);")
    literal = "'assets/' + figure.dataset.effectId + '.mp4'"
    assert script.count(literal) == 1 and "scrollTimer" not in script
    return script.replace(literal, "new URL(figure.dataset.effectId + '.mp4', clipRoot).href")


def untouched_copy(path):
    digest = hashlib.sha256(path.read_bytes()).digest()
    for folder in ARCHIVES:
        copy = folder / path.name
        if copy.is_file() and hashlib.sha256(copy.read_bytes()).digest() == digest:
            return True
    return False


def main():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SITE), *args], text=True).strip()

    assert Path(git("rev-parse", "--show-toplevel")).resolve() == SITE.resolve()
    assert git("remote", "get-url", "origin") == "https://github.com/Gaurox/bg2-hd-website.git"
    # Preserve the local category markup and translations, and verify that each
    # page refers to precisely the set of clips tested in the standalone board.
    clips = {path.stem: path for path in (BOARD / "assets").glob("*.mp4")}
    assert len(clips) == 21
    changes = {}
    for locale in ("", "fr", "de", "es", "ko", "pl"):
        path = SITE / locale / "gallery.html"
        page = path.read_bytes()
        ids = re.findall(rb'data-effect-id="([a-z0-9]+)"', page)
        assert len(ids) == 21 and {id_.decode() for id_ in ids} == clips.keys()
        for asset in (SCRIPT, STYLE):
            reference = asset.as_posix().encode() + b'"'
            assert page.count(reference) == 1, path
            page = page.replace(reference, reference[:-1] + b'?v=mp4"')
        changes[path] = page

    style_path = SITE / STYLE
    css = style_path.read_text(encoding="utf-8")
    css, count = re.subn(r"^\.effect-isolated-stage \.effect-layer-.*\n", "", css, flags=re.M)
    assert count == 2
    css += (".effect-isolated-stage .decoder { position: absolute; width: 1px; height: 1px; "
            "opacity: 0; pointer-events: none; }\n")
    script = media_script()

    # The replaced WebPs are generated, untracked copies. Only prune files
    # whose exact bytes still exist in an off-site comparison package.
    atlas_paths = []
    resolved = (SITE / CLIPS).resolve()
    assert resolved == SITE.resolve() / CLIPS
    for path in resolved.glob("*.webp"):
        if path.resolve().parent == resolved and untouched_copy(path):
            relative = path.relative_to(SITE.resolve()).as_posix()
            if not git("ls-files", "--", relative):
                atlas_paths.append(path)
    for source in clips.values():
        destination = SITE / CLIPS / source.name
        shutil.copyfile(source, destination)
        assert source.read_bytes() == destination.read_bytes()
    (SITE / SCRIPT).write_text(script, encoding="utf-8")
    style_path.write_text(css, encoding="utf-8")
    for path, data in changes.items():
        path.write_bytes(data)
        assert path.read_bytes() == data
    for path in atlas_paths:
        path.unlink()
    print(f"{len(changes)} galeries, {len(clips)} MP4, {len(atlas_paths)} doubles WebP retires")


if __name__ == "__main__":
    main()
