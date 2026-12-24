"""Give a QA save the world map of its game, as a new campaign would have (BP-BGT Worldmap keeps the old one).

  python compat_save_worldmap.py <save folder> <game folder>

Same rule as component 3 of BP-BGT Worldmap, which its author offers for the classic engine only: take the
current WORLDMAP.WMP / WORLDM25.WMP and copy the area flags of the save by area name.
"""
from pathlib import Path
import struct
import sys
import zlib


def areas(wmp):
    first = struct.unpack_from("<I", wmp, 12)[0]
    count, start = struct.unpack_from("<II", wmp, first + 0x20)
    return {wmp[start + i * 0xF0:start + i * 0xF0 + 8].split(b"\0")[0].lower(): start + i * 0xF0 + 0x30 for i in range(count)}


def describe(wmp):
    first = struct.unpack_from("<I", wmp, 12)[0]
    return (wmp[first:first + 8].split(b"\0")[0].decode(), *struct.unpack_from("<II", wmp, first + 8), len(areas(wmp)))


def main():
    save, game = Path(sys.argv[1]) / "BALDUR.SAV", Path(sys.argv[2])
    data, position, out = save.read_bytes(), 8, [save.read_bytes()[:8]]
    while position < len(data):
        length = struct.unpack_from("<I", data, position)[0]
        name = data[position + 4:position + 4 + length]
        plain, packed = struct.unpack_from("<II", data, position + 4 + length)
        body = zlib.decompress(data[position + 12 + length:position + 12 + length + packed])
        assert len(body) == plain
        position += 12 + length + packed
        text = name.rstrip(b"\0").decode().lower()
        if text in ("worldmap.wmp", "worldm25.wmp"):
            new = bytearray((game / "override" / text).read_bytes())
            old, now = areas(body), areas(bytes(new))
            for area in old.keys() & now.keys():
                new[now[area]:now[area] + 4] = body[old[area]:old[area] + 4]
            print(text, describe(body), "->", describe(bytes(new)), "flags kept", len(old.keys() & now.keys()))
            body = bytes(new)
        block = zlib.compress(body)
        out.append(struct.pack("<I", length) + name + struct.pack("<II", len(body), len(block)) + block)
    save.write_bytes(b"".join(out))


if __name__ == "__main__":
    main()
