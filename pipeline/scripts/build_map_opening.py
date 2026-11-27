"""Build a local BG2EE terrain-switch candidate against an unpatched game tree."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
from tempfile import TemporaryDirectory
import zlib

from build_graphics_inventory import KeyIndex
from water_wed import pointer_fields
from workspace_paths import ROOT, resolve_path_reference

KEY_RECORD = struct.Struct("<8sHI")
OVERLAY = struct.Struct("<HH8sHHII")
CELL = struct.Struct("<HHhBBH")
TILE = struct.Struct("<iii")
ARE, TIS, WED, PVRZ = 0x3F2, 0x3EB, 0x3E9, 0x404
VANILLA_PREFIX = {"AR": "ZV", "OH": "XV"}
AREA_VARIANT = re.compile(r"(?:AR|OH)[0-9]{4}N?")
BUILD_SHA = "b51093a49140b2b8a7c046b4652bb8e535be24ebbc12b1d735e0b94217a14d57"
MARKER = b"-- BG2HD local map terrain"
SCRIPT = Path("EEex_scripts/EEex_UncapFPS.lua")
LUA = Path(__file__).with_name("map_opening.lua")


def digest(path: Path) -> str | None:
    if not path.is_file():
        return None
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def page_name(tileset: str, page: int) -> str:
    name = f"{tileset[0]}{tileset[2:]}{page:02d}"
    if len(name) > 8:
        raise ValueError(f"unaddressable PVRZ: {name}")
    return name


def wed_cells(wed: bytes):
    pointer_fields(wed)
    count, _, headers = struct.unpack_from("<III", wed, 8)
    overlays = [OVERLAY.unpack_from(wed, headers + i * OVERLAY.size) for i in range(count)]
    width, height, _, _, _, tilemap, lookup = overlays[0]
    if not width or not height or tilemap + CELL.size * width * height > len(wed):
        raise ValueError("invalid WED base tilemap")
    cells = []
    for cell in CELL.iter_unpack(wed[tilemap : tilemap + CELL.size * width * height]):
        index, length, alternate, flags, rate, extra = cell
        indices = struct.unpack_from(f"<{length}H", wed, lookup + 2 * index)
        if not length or alternate < -1:
            raise ValueError("invalid WED tile lookup")
        cells.append((indices, alternate, flags, rate, extra))
    return overlays, cells, headers


def make_bank(name: str, source, overrides, reserved, detached: bool, allow_rain: bool = False):
    original_wed = source.resolve(source.by_key[name, WED])
    wed_path = overrides.get((name, "WED"))
    wed = wed_path.read_bytes() if wed_path else original_wed
    overlays, cells, headers = wed_cells(wed)
    stock, stock_cells, _ = wed_cells(original_wed)
    width, height, base_name, *_ = overlays[0]
    base_tis = base_name.decode("ascii").rstrip("\0 ").upper()
    if stock[0][:3] != overlays[0][:3] or cells != stock_cells:
        raise ValueError("base_wed_differs_from_stock")
    if not AREA_VARIANT.fullmatch(base_tis) or (detached and base_tis != name):
        raise ValueError("unsupported_base_tis")
    if allow_rain and ((base_tis + "R", TIS) in source.by_key or (base_tis + "R", "TIS") in overrides):
        raise ValueError("distinct_rain_base_tis")
    if allow_rain and not detached and any(layer[2].strip(b"\0 ") for layer in overlays[1:]):
        raise ValueError("native_overlays_require_detached_rain_switch")
    flags = 0
    for cell in cells:
        flags |= cell[2]
    slots = [slot for slot, layer in enumerate(overlays[1:], 1)
             if layer[:2] == (0, 0) and not layer[2].strip(b"\0 ")
             and not flags & (1 << slot)]
    if not slots and not detached:
        raise ValueError("no_free_overlay_slot")
    slot = None if detached else (2 if 2 in slots else slots[0])

    raw_stock, stock_count, stock_stride = source.resolve_tileset(source.by_key[base_tis, TIS])
    hd_path = overrides[(base_tis, "TIS")]
    hd = hd_path.read_bytes()
    hd_count, hd_stride, offset, side = struct.unpack_from("<4I", hd, 8)
    if (hd[:8] != b"TIS V1  " or (stock_stride, hd_stride, side) != (12, 12, 256)
            or offset < 24 or offset + hd_count * hd_stride != len(hd)):
        raise ValueError("incompatible_tis_format")
    stock_tiles = list(TILE.iter_unpack(raw_stock))
    hd_tiles = list(TILE.iter_unpack(hd[offset:]))
    used = {tile for indices, alt, *_ in cells for tile in (*indices, alt) if tile >= 0}
    limit = min(stock_count, hd_count)
    repaired_cells = []
    if max(used) >= limit:
        # A stock WED can retain secondary indices even when both TISes lack
        # those tiles. Only clear them on single-layer maps with no door tiles.
        upper = max(stock_count, hd_count)
        if (detached or struct.unpack_from("<I", wed, 12)[0]
                or any(layer[:2] != (0, 0) or layer[2].strip(b"\0 ") for layer in overlays[1:])
                or any(flags or max(indices) >= limit or limit <= alt < upper
                       for indices, alt, flags, *_ in cells)):
            raise ValueError("indices_outside_tis")
        for index, (indices, alt, flags, rate, extra) in enumerate(cells):
            if alt >= upper:
                repaired_cells.append(index)
                cells[index] = (indices, -1, flags, rate, extra)
        used = {tile for tile in used if tile < limit}

    alias = VANILLA_PREFIX[name[:2]] + name[2:]
    aliases = {}
    sizes = {}
    for page in sorted({page for page, _, _ in stock_tiles if page >= 0}):
        canonical = page_name(base_tis, page)
        new = page_name(alias, page)
        resource = source.by_key[canonical, PVRZ]
        native = source.resolve(resource)
        header = zlib.decompressobj().decompress(native[4:], 52)
        magic, _, fmt, _, _, h, w, depth, surfaces, faces, mips, extra = struct.unpack("<IIQ9I", header)
        if (magic != 0x03525650 or fmt not in (7, 9, 11) or min(w, h) < 64
                or (depth, surfaces, faces, mips) != (1, 1, 1, 1)
                or 52 + extra + ((w + 3) // 4) * ((h + 3) // 4) * (8 if fmt == 7 else 16)
                != int.from_bytes(native[:4], "little")):
            raise ValueError("incompatible_stock_pvr")
        sizes[page] = (w, h)
        aliases[new] = resource.locator
    for page, x, y in stock_tiles:
        if page < 0:
            continue
        w, h = sizes[page]
        if not (0 <= x <= w - 64 and 0 <= y <= h - 64):
            raise ValueError("stock_tile_outside_pvr")
    if reserved.intersection({alias, alias + "R", *aliases}):
        raise ValueError("alias_collision")

    classes = {}
    grid = []
    pages = {hd_tiles[tile][0] for tile in used} - {-1}
    if any(page < 0 or (page_name(base_tis, page), "PVRZ") not in overrides for page in pages):
        raise ValueError("missing_hd_page")
    for indices, alt, *_ in cells:
        group = tuple(sorted({hd_tiles[tile][0] for tile in (*indices, alt)
                              if tile >= 0 and hd_tiles[tile][0] >= 0}))
        grid.append(classes.setdefault(group, len(classes) + 1))
    if len(classes) > 0xFFFF:
        raise ValueError("too_many_page_groups")

    patched = None
    if slot is not None:
        patched = bytearray(wed)
        for index in repaired_cells:
            struct.pack_into("<h", patched, overlays[0][5] + index * CELL.size + 4, -1)
        patched.extend(CELL.pack(0, 1, -1, 0, 0, 0) + b"\0\0")
        OVERLAY.pack_into(patched, headers + slot * OVERLAY.size, 1, 1,
                          alias.encode(), 0, 0, len(wed), len(wed) + CELL.size)
    tis = b"TIS V1  " + struct.pack("<4I", stock_count, TILE.size, 24, 64) + raw_stock
    groups = ",".join("{" + ",".join(map(str, group)) + "}" for group in classes)
    encoded_grid = "".join(f"{cell:04x}" for cell in grid)
    bank = "detached=true" if detached else f"slot={slot}"
    if allow_rain:
        bank += ",rain=true"
    owner = f',hd="{base_tis}"' if base_tis != name else ""
    lua = (f'{name}={{{bank},alias="{alias}"{owner},w={width},h={height},'
           f'groups={{{groups}}},grid="{encoded_grid}"}}')
    info = {
        "width": width, "height": height, "hd_pages": len(pages),
        "stock_pages": len(aliases), "slot": slot, "alias": alias,
        "hd_tiles": hd_count, "stock_tiles": stock_count, "detached": detached,
        "base_wed_sha256": hashlib.sha256(wed).hexdigest(), "hd_tis_sha256": digest(hd_path),
    }
    if base_tis != name:
        info["hd_tis"] = base_tis
    if allow_rain:
        info["rain"] = True
    if repaired_cells:
        info["cleared_invalid_secondary_cells"] = len(repaired_cells)
    return patched, tis, alias, aliases, lua, info


def installed_variants(source, overrides, selected):
    variants = {ref for ref, kind in overrides if kind == "TIS" and AREA_VARIANT.fullmatch(ref)}
    for (ref, kind), resource in source.by_key.items():
        if kind != WED or ref in variants or (selected and ref not in selected) or not AREA_VARIANT.fullmatch(ref):
            continue
        area = ref[:6]
        if (area, ARE) not in source.by_key and (area, "ARE") not in overrides:
            continue
        # A playable WED can use another area's TIS, as OH6460 uses OH8100.
        original = source.resolve(resource)
        if len(original) < 20 or original[:8] != b"WED V1.3":
            continue
        headers = struct.unpack_from("<I", original, 16)[0]
        if headers + OVERLAY.size > len(original):
            continue
        owner = OVERLAY.unpack_from(original, headers)[2].decode("ascii").rstrip("\0 ").upper()
        if (owner, "TIS") in overrides:
            variants.add(ref)
    return variants


def build(game: Path, output: Path, selected: set[str], route2: bool = False,
          rain_areas: frozenset[str] = frozenset()):
    if digest(game / "BaldurReal.exe") != BUILD_SHA:
        raise ValueError("BG2EE x64 2.7.3.0 Steam executable required")
    if output.exists() or output == game or game in output.parents:
        raise ValueError("choose a new output directory outside the game")
    original = (game / SCRIPT).read_bytes()
    if MARKER in original or b"BG2 HD map optimization pilot" in original:
        raise ValueError("use the EEex base script before applying the map pilot")
    if b"function EEex_UncapFPS_LuaHook_CheckKeyboardScroll()" not in original:
        raise ValueError("EEex map callback absent")
    source = KeyIndex(game)
    if source.duplicates:
        raise ValueError("ambiguous KEY resource names")
    key = bytearray((game / "chitin.key").read_bytes())
    _, count, _, offset = struct.unpack_from("<4I", key, 8)
    if len(key) != offset + count * KEY_RECORD.size:
        raise ValueError("unexpected data layout after the KEY resource table")

    override = game / "override"
    overrides = {}
    for path in override.iterdir():
        if path.is_file():
            identity = (path.stem.upper(), path.suffix[1:].upper())
            if identity in overrides:
                raise ValueError(f"ambiguous override resource: {path.name}")
            overrides[identity] = path
    reserved = {ref for ref, _ in source.by_key} | {ref for ref, _ in overrides}
    pointer = ROOT / "pipeline/water/route2-registry-current.json"
    protected = {entry["wed"] for entry in json.loads(pointer.read_text(encoding="utf-8"))["identities"]}
    variants = installed_variants(source, overrides, selected)
    if selected - variants:
        raise ValueError(f"unknown installed variants: {', '.join(sorted(selected - variants))}")
    if rain_areas - (selected or variants):
        raise ValueError("rain areas must belong to the selected WED variants")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="map-opening-", dir=output.parent) as temp:
        stage = Path(temp) / "bundle"
        (stage / "override").mkdir(parents=True)
        files = {}

        def emit(relative, data):
            destination = stage / relative
            destination.parent.mkdir(exist_ok=True, parents=True)
            destination.write_bytes(data)
            files[str(relative).replace("\\", "/")] = {
                "before": digest(game / relative), "after": digest(destination)
            }

        active, excluded, tables, detached_rows = {}, {}, [], []
        aliases_total = 0
        for ref in sorted(selected or variants):
            detached = ref in protected
            if detached and not route2:
                excluded[ref] = "water_registry_wed"
                continue
            try:
                wed, tis, alias, aliases, lua, info = make_bank(
                    ref, source, overrides, reserved, detached, ref in rain_areas)
            except (KeyError, ValueError, RuntimeError, struct.error, zlib.error) as error:
                excluded[ref] = str(error)
                continue
            active[ref] = info
            tables.append(lua)
            reserved.update({alias, alias + "R", *aliases})
            for name, locator in aliases.items():
                key.extend(KEY_RECORD.pack(name.encode(), PVRZ, locator))
            aliases_total += len(aliases)
            if wed is not None:
                existing_wed = overrides.get((ref, "WED"))
                emit(Path("override") / (existing_wed.name if existing_wed else ref + ".WED"), wed)
            else:
                weather = " rain" if info.get("rain") else ""
                detached_rows.append(f"{ref} {alias} {info['hd_tiles']} {info['stock_tiles']}{weather}")
            emit(Path("override") / (alias + ".TIS"), tis)
        if rain_areas - active.keys():
            raise ValueError({ref: excluded[ref] for ref in rain_areas - active.keys()})
        if active:
            struct.pack_into("<I", key, 12, count + aliases_total)
            emit(Path("chitin.key"), key)
            terrain = ",\n".join(tables).encode()
            emit(SCRIPT, original + b"\n\n" + MARKER + b"\ndo\nlocal terrain = {\n"
                 + terrain + b"\n}\n" + LUA.read_bytes() + b"\nend\n")
        if detached_rows:
            if (game / "IEE-map-terrain.index").exists():
                raise ValueError("use a game without the detached terrain index")
            emit(Path("IEE-map-terrain.index"),
                 ("BG2HD_MAP_TERRAIN 1\n" + "\n".join(detached_rows) + "\n").encode())
        receipt = {"game": str(game), "variants": active, "excluded": excluded,
                   "bif_aliases": aliases_total, "files": files}
        (stage / "map-opening.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
    print(f"{len(active)} prepared, {len(excluded)} kept on HD, {aliases_total} native BIF aliases")
    print(dict(Counter(excluded.values())))


def make_test_copy(game: Path, bundle: Path, destination: Path):
    if (destination.exists() or game in destination.parents or bundle in destination.parents
            or destination == bundle or destination == game):
        raise ValueError("choose a new test copy directory outside the source and bundle")
    receipt = json.loads((bundle / "map-opening.json").read_text(encoding="utf-8"))
    if not receipt["variants"]:
        raise ValueError("no compatible variants to test")
    destination.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="map-opening-game-", dir=destination.parent) as temp:
        stage = Path(temp) / "game"
        shutil.copytree(game, stage)
        for name, hashes in receipt["files"].items():
            path = stage / name
            if digest(path) != hashes["before"] or digest(bundle / name) != hashes["after"]:
                raise ValueError(f"source or generated file changed: {name}")
            shutil.copyfile(bundle / name, path)
            if digest(path) != hashes["after"]:
                raise ValueError(f"test copy verification failed: {name}")
        stage.rename(destination)
    print(f"Test copy: {destination}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default="config://bg2ee_game_root")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--area", action="append", default=[], help="installed WED variant, repeatable")
    parser.add_argument("--route2", action="store_true", help="use the detached renderer bank for Route 2 WEDs")
    parser.add_argument("--rain-area", action="append", default=[], help="opt in a compatible WED to rain switching")
    parser.add_argument("--test-copy", type=Path, help="optionally patch a new copy of the input game")
    args = parser.parse_args()
    game = resolve_path_reference(args.game, required=True).resolve()
    bundle = args.output.resolve()
    build(game, bundle, {name.upper() for name in args.area}, args.route2,
          frozenset(name.upper() for name in args.rain_area))
    if args.test_copy:
        make_test_copy(game, bundle, args.test_copy.resolve())


if __name__ == "__main__":
    main()
