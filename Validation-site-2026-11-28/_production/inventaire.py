import json
import re
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
SITE = Path("G:/AI/bg2-hd-website")
MEDIA = re.compile(r'src="(?:\.\./)*(assets/[^"]+\.(?:png|jpe?g|webp|mp4|gif))"', re.I)
rows = {}
pages_in_order = sorted(SITE.rglob("*.html"),
                        key=lambda p: (len(p.relative_to(SITE).parts), p.as_posix()))
for page in pages_in_order:
    rel = page.relative_to(SITE).as_posix()
    source = page.read_text(encoding="utf-8")
    for m in re.finditer(r'<div\b[^>]*\sdata-compare(?:-three)?(?=\s|>)[^>]*>', source):
        count = 2 if "data-compare-three" in m[0] else 1
        ends = list(re.finditer(r"<input\b[^>]+>", source[m.end():m.end()+7500]))
        if len(ends) < count:
            continue
        media = tuple(dict.fromkeys(MEDIA.findall(source[m.end():m.end()+ends[count-1].end()])))
        media = tuple(x for x in media if x.lower().endswith(".mp4")) or media
        if len(media) < 2 or ("/" in rel and media not in rows):
            continue
        rows.setdefault(media, []).append([rel, source.count("\n", 0, m.start())+1])
    if "/" not in rel:
        for m in re.finditer(r'<figure\b[^>]*>(.*?)</figure>', source, re.S):
            media = tuple(dict.fromkeys(MEDIA.findall(m[1])))
            if len(media) >= 2 and not any(media == key for key in rows):
                if re.search(r'vanilla|original|before|avant|compare', m[0], re.I):
                    rows.setdefault(media, []).append([rel, source.count("\n", 0, m.start())+1])

extra = [
    ("gallery.html", 449, "gallery-alpha-am0700a-vanilla-x4-spline-fit1-refined.webp"),
    ("gallery.html", 452, "gallery-animation-fire1-large-flame-vanilla-x4-inset-contour.webp"),
    ("gallery.html", 455, "gallery-animation-am0205a-pod-vanilla-x4.webp"),
    ("gallery.html", 458, "gallery-animation-am0205e-orifice-vanilla-x4-filled.webp"),
    ("gallery.html", 461, "creature-sprite-studies.webp"),
    ("water.html", 215, "water-process/ar1600-contour-matte-comparison.png"),
    ("effects.html", 59, "effects-process/ingame-magic-missile.webp"),
]
for page, line, path in extra:
    rows.setdefault(("assets/images/"+path,), []).append([page,line])

items = [{"id": i, "assets": media, "pages": pages}
         for i, (media, pages) in enumerate(rows.items(), 1)]
(ROOT / "_production" / "inventaire-site.json").write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
thumb = Image.new("RGB", (1200, ((len(items)+3)//4)*185), "#252525")
draw = ImageDraw.Draw(thumb)
for j, row in enumerate(items):
    x, y = (j%4)*300, (j//4)*185
    ref = row["assets"][0]
    path = SITE / ref
    try:
        if path.suffix == ".mp4":
            from io import BytesIO
            raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", "1", "-i", str(path),
                                           "-vf", "scale=288:-1", "-frames:v", "1", "-f", "image2pipe",
                                           "-vcodec", "png", "-"])
            im = Image.open(BytesIO(raw))
        else:
            im = Image.open(path)
        im.thumbnail((294, 150))
        thumb.paste(im.convert("RGB"), (x,y))
    except (OSError, subprocess.CalledProcessError):
        pass
    draw.text((x+2,y+150), f'{row["id"]} {row["pages"][0][0]}', fill="white")
    draw.text((x+2,y+165), path.stem[:45], fill="white")
thumb.save(ROOT / "_production" / "planche-site.jpg", quality=90)
for row in items:
    print(row["id"], row["pages"][:2], row["assets"][0])
