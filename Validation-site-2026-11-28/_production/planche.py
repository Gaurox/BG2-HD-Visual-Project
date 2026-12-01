import sys
from pathlib import Path

from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
pattern = sys.argv[1]
paths = sorted(root.glob(pattern))
cols = 4
sheet = Image.new("RGB", (1280, ((len(paths)+cols-1)//cols)*195), "#222")
draw = ImageDraw.Draw(sheet)
for j, path in enumerate(paths):
    x, y = j%cols*320, j//cols*195
    with Image.open(path) as image:
        image.thumbnail((318, 172))
        sheet.paste(image, (x, y))
    draw.text((x+2, y+174), path.stem, fill="white")
sheet.save(root / sys.argv[2], quality=92)
