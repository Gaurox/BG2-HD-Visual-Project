"""Generate x64 import library definitions from the installed EEex DLL exports."""

import argparse
import struct
from pathlib import Path


def describe_exports(path):
    data = path.read_bytes()
    u = lambda fmt, at: struct.unpack_from("<" + fmt, data, at)
    pe, = u("I", 0x3c)
    number, = u("H", pe+6)
    optional_size, = u("H", pe+20)
    optional = pe+24
    assert u("H", optional)[0] == 0x20B
    sections = []
    for i in range(number):
        pos = optional + optional_size + i*40
        virtual_size, rva, raw_size, raw_at = u("IIII", pos+8)
        flags, = u("I", pos+36)
        sections.append((rva, rva+max(raw_size, virtual_size), raw_at, flags))

    def section(rva):
        return next(s for s in sections if s[0] <= rva < s[1])

    def raw(rva):
        start, _, raw_at, _ = section(rva)
        return raw_at + rva-start

    directory, size = u("II", optional+112)
    count, pointers, names, ordinals = u("IIII", raw(directory)+24)
    definition = ["LIBRARY " + path.name, "EXPORTS"]
    for i in range(count):
        name_rva, = u("I", raw(names)+i*4)
        ordinal, = u("H", raw(ordinals)+i*2)
        export_rva, = u("I", raw(pointers)+ordinal*4)
        start = raw(name_rva)
        name = data[start:data.index(b"\0", start)].decode("ascii")
        flags = section(export_rva)[3]
        is_data = not (flags & 0x20000000) and not (directory <= export_rva < directory+size)
        definition.append("  " + name + (" DATA" if is_data else ""))
    return "\n".join(definition) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("eeex_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name in ("InfinityLoaderCommon", "InfinityLoaderUtil", "LuaProvider"):
        definition = describe_exports(args.eeex_root / (name + ".dll"))
        (args.output / (name + ".def")).write_text(definition, encoding="ascii")
