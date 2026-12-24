"""Create and modify light QA clones of the r3 witness (hard links for read-only assets).

  create <mod> [--source GAME]                 clone, own window title, own Documents profile, seed
  install <mod> --archive ZIP --tp2 mod/x.tp2 --language N --components 0 1
  rebase <mod> (same options as install)        recommended order: mod, then EEex, then r3
  weidu <mod> --tp2 bg2hd/bg2hd.tp2 --language 1 --uninstall 10 20 ...
  audit <mod>                                  r3 resources rewritten by the mod, mixed tile sizes
  verify <mod>                                 prove that the witness files are untouched
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[3] / "backups/compat-tests"
WITNESS = ROOT / "2026-12-23-r3-express/game"
PILOT = ROOT / "r3-mods"
SEED = ROOT / "2026-12-23-r3-express/Q-PROM-2"
SEED_SLOT = "000000040-Q-PROM-2"
DOCUMENTS = Path.home() / "Documents"
# Never edited in place by WeiDU or the game. Everything else, override included, is copied.
LINKED = ("bg2hd/payload/", "iee-assets/", "data/", "movies/", "music/")
LINK_MINIMUM = 64 * 1024
SKIPPED = re.compile(r"BG2HD-.*\.zip|.*\.log|SETUP-.*\.DEBUG|override/QAT\d+\.lua", re.I)


def say(text):
    print(text, flush=True)


def title(mod):
    return f"BG2EE - BG2HD r3 QA {mod}"


def paths(mod):
    if not re.fullmatch(r"[A-Za-z0-9-]+", mod):
        raise SystemExit("Mod name: letters, digits and dashes only")
    return PILOT / mod, PILOT / mod / "game"


def stamp(path):
    state = path.stat()
    return [state.st_size, state.st_mtime_ns]


def localize(game):
    """Point the copied installer state at the clone: r3 removal follows these absolute paths."""
    folder = game / "bg2hd/state"
    launcher = json.loads((folder / "steam-launcher.json").read_text(encoding="utf-8-sig"))
    original = launcher["game_root"]

    def move(value):
        if isinstance(value, dict):
            return {key: move(item) for key, item in value.items()}
        if isinstance(value, list):
            return [move(item) for item in value]
        if isinstance(value, str) and value.lower().startswith(original.lower()):
            return str(game) + value[len(original):]
        return value

    if original.lower() == str(game).lower():
        return
    for state in folder.rglob("*.json"):
        data = json.loads(state.read_text(encoding="utf-8-sig"))
        moved = move(data)
        if moved != data:
            state.write_text(json.dumps(moved, indent=2, ensure_ascii=False), encoding="utf-8")


def create(args):
    home, game = paths(args.mod)
    if game.exists():
        raise SystemExit(f"{game} already exists")
    source = args.source.resolve()
    profile = DOCUMENTS / title(args.mod)
    if profile.exists():
        raise SystemExit(f"{profile} already exists")
    started, linked, copied = time.monotonic(), {}, 0
    for folder, _, names in os.walk(source):
        for name in names:
            origin = Path(folder) / name
            relative = origin.relative_to(source).as_posix()
            if SKIPPED.fullmatch(relative) and relative != "WeiDU.log":
                continue
            target = game / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if relative.startswith(LINKED) and origin.stat().st_size >= LINK_MINIMUM:
                os.link(origin, target)
                linked[relative] = stamp(origin)
            else:
                shutil.copy2(origin, target)
                copied += origin.stat().st_size
    engine = game / "engine.lua"
    engine.write_text(re.sub(r'engine_name = ".*"', f'engine_name = "{title(args.mod)}"',
                             engine.read_text(encoding="utf-8")), encoding="utf-8")
    localize(game)
    source_title = re.search(r'engine_name = "(.*)"', (source / "engine.lua").read_text(encoding="utf-8"))[1]
    profile.mkdir()
    shutil.copy2(DOCUMENTS / source_title / "Baldur.lua", profile)
    shutil.copytree(SEED, profile / "save" / SEED_SLOT)
    (home / "clone.json").write_text(json.dumps({"source": str(source), "linked": linked}), encoding="utf-8")
    say(f"{game}\n{len(linked)} linked, {copied / 2**30:.1f} GB copied, {time.monotonic() - started:.0f} s\nprofile {profile}")


def verify(args):
    home, _ = paths(args.mod)
    record = json.loads((home / "clone.json").read_text(encoding="utf-8"))
    source = Path(record["source"])
    changed = [name for name, expected in record["linked"].items()
               if not (source / name).is_file() or stamp(source / name) != expected]
    say(f"witness: {len(record['linked'])} linked files, {len(changed)} changed")
    if changed:
        raise SystemExit("Witness modified: " + ", ".join(changed[:10]))


def tile_faults(path):
    """Count tiles of an x4 PVRZ tileset placed off its grid, e.g. written for native 64 px pages.

    Every page of a tileset repeats the same tile positions; a position used once is foreign.
    """
    data = path.read_bytes()
    count, size, header, edge = struct.unpack_from("<4I", data, 8)
    if data[:4] != b"TIS " or size != 12 or edge <= 64:
        return 0
    tiles = [tile for tile in struct.iter_unpack("<iII", data[header:header + count * size]) if tile[0] >= 0]
    uses = Counter((x, y) for _, x, y in tiles)
    return sum(uses[x, y] == 1 for _, x, y in tiles) if len({page for page, _, _ in tiles}) > 2 else 0


def map_cells(files, area):
    """What every map cell really shows: content of the PVRZ page and position in it."""
    wed, tis = files[area + ".wed"].read_bytes(), files[area + ".tis"].read_bytes()
    base = struct.unpack_from("<I", wed, 16)[0]
    width, height = struct.unpack_from("<HH", wed, base)
    cells, lookup = struct.unpack_from("<II", wed, base + 16)
    pages = {}
    result = []
    for cell in range(width * height):
        first = struct.unpack_from("<H", wed, cells + cell * 10)[0]
        tile = struct.unpack_from("<H", wed, lookup + first * 2)[0]
        page, x, y = struct.unpack_from("<iII", tis, 24 + tile * 12)
        if page not in pages:
            path = files.get(f"{area[0]}{area[2:]}{page:02d}.pvrz")
            pages[page] = hashlib.md5(path.read_bytes()).digest() if path else page
        result.append((pages[page], x, y))
    return result


class Packed:
    """A resource inside a BIF, with the two Path methods the audit needs."""
    def __init__(self, bif, offset, size, header=b""):
        self.bif, self.offset, self.size, self.header = bif, offset, size, header

    def read_bytes(self):
        with self.bif.open("rb") as stream:
            stream.seek(self.offset)
            return self.header + stream.read(self.size)


def packed(game, wanted):
    """Game resources outside override. BGGO moves its maps, and the r3 ones it replaces, into its own BIFs."""
    kinds = {0x3E9: ".wed", 0x3EB: ".tis", 0x404: ".pvrz", 0x3F2: ".are", 0x3EC: ".mos", 0x001: ".bmp", 0x3E8: ".bam"}
    key = (game / "chitin.key").read_bytes()
    bifs, count, bif_table, table = struct.unpack_from("<4I", key, 8)
    found, opened = {}, {}
    for index in range(count):
        name, kind, locator = struct.unpack_from("<8sHI", key, table + index * 14)
        name = name.split(b"\0")[0].decode("latin1").lower() + kinds.get(kind, "?")
        if kind in kinds and name in wanted:
            found[name] = kind, locator
    result = {}
    for name, (kind, locator) in found.items():
        number = locator >> 20
        if number not in opened:
            offset, length = struct.unpack_from("<IH", key, bif_table + number * 12 + 4)
            path = game / key[offset:offset + length].split(b"\0")[0].decode("latin1").replace("\\", "/").replace(":", "/")
            if not path.is_file() or path.open("rb").read(8) != b"BIFFV1  ":
                opened[number] = None
                continue
            with path.open("rb") as stream:
                files, tilesets, start = struct.unpack("<3I", stream.read(20)[8:])
                stream.seek(start)
                entries = stream.read(files * 16 + tilesets * 20)
            opened[number] = path, files, entries
        if not opened[number]:
            continue
        path, files, entries = opened[number]
        if kind == 0x3EB:
            _, offset, tiles, size = struct.unpack_from("<4I", entries, files * 16 + ((locator >> 14 & 0x3F) - 1) * 20)
            result[name] = Packed(path, offset, tiles * size, struct.pack("<8s4I", b"TIS V1  ", tiles, size, 24, 64))
        else:
            _, offset, size = struct.unpack_from("<3I", entries, (locator & 0x3FFF) * 16)
            result[name] = Packed(path, offset, size)
    return result


def sprite_owners(game):
    """HD creature sprites by BAM name, from the 24-byte resource records of the r3 catalog."""
    data = next((game / "iee-assets/creature-sprites").glob("*.catalog")).read_bytes()
    size, name = 24, re.compile(rb"[A-Z0-9_#$!-]{3,8}\0*")
    start = data.find(b"MTANG21\0") - 16
    while start >= size and name.fullmatch(data[start - 8:start]):
        start -= size
    owners = {}
    while name.fullmatch(data[start + 16:start + size]):
        owners.setdefault(data[start + 16:start + size].rstrip(b"\0").decode().lower(), set()).add(
            struct.unpack_from("<I", data, start + 12)[0])
        start += size
    return owners


def bam_slots(data):
    """Frame size shown by every (cycle, slot) of a BAM V1, which is what the HD effect renderer compares."""
    if data[:4] == b"BAMC":
        data = zlib.decompress(data[12:])
    if data[:8] != b"BAM V1  ":
        return None
    frames, cycles = struct.unpack_from("<HB", data, 8)
    entries, _, lookup = struct.unpack_from("<3I", data, 12)
    slots = []
    for cycle in range(cycles):
        count, first = struct.unpack_from("<HH", data, entries + frames * 12 + cycle * 4)
        for slot in range(count):
            frame = struct.unpack_from("<H", data, lookup + (first + slot) * 2)[0]
            if frame < frames:
                slots.append((cycle, slot, *struct.unpack_from("<HH", data, entries + frame * 12)))
    return slots


def hd_effects(game, names):
    """HD effects among `names`: {name: {(cycle, slot): (width, height)}} from the r3 registry."""
    data = (game / "iee-assets/effects/EffectAnimations-X4.registry").read_bytes()
    result = {}
    for name in names:
        # A name can also occur inside a neighbouring record: keep the occurrence which reads as a record.
        for match in re.finditer(re.escape(name.upper().encode("latin1").ljust(8, b"\0")), data):
            offset = match.end()
            frames, cycles = struct.unpack_from("<II", data, offset)
            if not 0 < frames < 65536 or not 0 < cycles < 256 or offset + 8 + frames * 8 >= len(data):
                continue
            sizes = [struct.unpack_from("<II", data, offset + 8 + index * 8) for index in range(frames)]
            offset += 8 + frames * 8
            slots = {}
            for cycle in range(cycles):
                count = struct.unpack_from("<I", data, offset)[0]
                if not 0 < count < 65536 or offset + 4 + count * 4 > len(data):
                    break
                for slot, frame in enumerate(struct.unpack_from(f"<{count}I", data, offset + 4)):
                    slots[cycle, slot] = sizes[frame] if frame < frames else None
                offset += 4 + count * 4
            else:
                result[name] = slots
                break
    return result


def audit(args):
    home, game = paths(args.mod)
    source = Path(json.loads((home / "clone.json").read_text(encoding="utf-8"))["source"])
    before = {path.name.lower(): path for path in (source / "override").iterdir() if path.is_file()}
    after = {path.name.lower(): path for path in (game / "override").iterdir() if path.is_file()}
    changed = sorted(name for name, path in after.items() if name in before and not name.startswith("m_qa")
                     and path.read_bytes() != before[name].read_bytes())
    lines = [f"new={len(set(after) - set(before))} missing={len(set(before) - set(after))} rewritten={len(changed)}"]
    for name in changed:
        faults = tile_faults(after[name]) if name.endswith(".tis") else 0
        known = tile_faults(before[name]) if name.endswith(".tis") else 0
        lines.append(f"{name} {before[name].stat().st_size} -> {after[name].stat().st_size}"
                     + (f" FOREIGN TILES {faults}" if faults > known else ""))
    # A mod can rewrite one half of a map: r3 tiles read through another WED are scrambled (Fixpack, OH5000).
    for area in sorted({name[:-4] for name in changed if name.endswith((".wed", ".tis"))}):
        if all(area + suffix in files for suffix in (".wed", ".tis") for files in (before, after)):
            old, new = map_cells(before, area), map_cells(after, area)
            moved = sum(a != b for a, b in zip(old, new)) + abs(len(old) - len(new))
            if moved:
                lines.append(f"{area} MAP CELLS CHANGED {moved}/{len(old)}: look at it in game")
    # Files taken out of override: what the game reads instead.
    gone = set(before) - set(after)
    if gone:
        fallback = packed(game, gone)
        for area in sorted({name[:-4] for name in gone if name.endswith((".tis", ".wed"))}):
            state = []
            for suffix in (".wed", ".tis"):
                name = area + suffix
                if name in gone:
                    same = name in fallback and fallback[name].read_bytes() == before[name].read_bytes()
                    state.append(f"{suffix[1:]}={'same bytes, packed' if same else 'replaced' if name in fallback else 'LOST'}")
                else:
                    state.append(f"{suffix[1:]}={'r3' if name in before else 'game'}")
            lines.append(f"{area} LEFT OVERRIDE {' '.join(state)}: look at it in game")
        rest = Counter(name.rsplit('.', 1)[-1] for name in gone)
        lines.append("left override by type: " + " ".join(f"{kind}={count}" for kind, count in sorted(rest.items())))
    owners = sprite_owners(source)
    replaced = [name[:-4] for name in after if name.endswith(".bam") and name[:-4] in owners and
                (name not in before or after[name].read_bytes() != before[name].read_bytes())]
    # A new BIF can bring other frames too, only visible where override is silent.
    known = packed(source, {name + ".bam" for name in owners})
    replaced += [name[:-4] for name, item in packed(game, {name + ".bam" for name in owners}).items()
                 if name not in after and (name not in known or known[name].read_bytes() != item.read_bytes())]
    if replaced:
        animations = sorted({f"0x{animation:04X}" for name in replaced for animation in owners[name]})
        lines.append(f"HD SPRITES REPLACED {len(replaced)}/{len(owners)}: native rendering if the frames differ; "
                     f"animations {' '.join(animations)}")
    # HD effects are chosen by name, slot and frame size only: a repainted BAM of the same size stays hidden.
    effects = [name[:-4] for name in after if name.endswith(".bam") and
               (name not in before or after[name].read_bytes() != before[name].read_bytes())]
    hd = hd_effects(source, effects)
    stock = packed(source, {name + ".bam" for name in hd})
    for name in sorted(hd):
        old = before.get(name + ".bam") or stock.get(name + ".bam")
        data = after[name + ".bam"].read_bytes()
        if old and old.read_bytes() == data:
            continue
        slots = bam_slots(data) or []
        same = sum(hd[name].get((cycle, slot)) == (width, height) for cycle, slot, width, height in slots)
        lines.append(f"HD EFFECT {name}: r3 image may replace the mod's (same frame size), look at {same}/{len(slots)} slots")
    (home / f"audit-{time.strftime('%Y%m%d-%H%M%S')}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    say("\n".join(lines))


def run_weidu(home, game, tp2, language, action, components, label, whole=False, answers=()):
    tp2 = tp2.replace("\\", "/")
    executable = game / "weidu-qa.exe"  # the renamed WeiDU 251 of r3: never runs setup-bg2hd by itself
    if not executable.is_file():
        shutil.copy2(game / "setup-bg2hd.exe", executable)
    log = home / f"weidu-{time.strftime('%Y%m%d-%H%M%S')}-{label}.log"
    command = [str(executable), tp2, "--game", ".", "--use-lang", "fr_FR", "--language", str(language), "--no-exit-pause",
               "--skip-at-view", "--noautoupdate", "--log", str(log)]
    command += ["--uninstall"] if whole else [f"--force-{action}-list", *map(str, components)]
    started = time.monotonic()
    # Some mods ask questions (ACTION_READLN) and loop on a closed input: give the answers in order.
    result = subprocess.run(command, cwd=game, input="".join(f"{item}\n" for item in answers).encode("ascii"),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (home / (log.stem + ".out")).write_bytes(result.stdout)
    text = result.stdout.decode("utf-8", "replace")
    for line in dict.fromkeys(text.splitlines()):
        if re.match(r"SUCCESSFULLY INSTALLED", line) and len(components) > 20:
            continue
        if re.search(r"SUCCESS|SUCC|WARNING|ERROR|NOT INSTALLED|AVERTISSEMENT|ERREUR", line, re.I):
            say(line[:200])
    installed = (game / "WeiDU.log").read_text(encoding="utf-8", errors="replace").replace("\\", "/").lower()
    present = {int(item) for item in re.findall(r"^~" + re.escape(tp2.lower()) + r"~ #\d+ #(\d+)", installed, re.M)}
    wanted = set(map(int, components))
    good = wanted <= present if action == "install" else not wanted & present
    say(f"WeiDU exit={result.returncode} components={'OK' if good else 'BAD'} {time.monotonic() - started:.0f} s log={log}")
    if not good:
        raise SystemExit("Components do not match the request")


def extract(args, home, game):
    digest = hashlib.sha256(args.archive.read_bytes()).hexdigest()
    with zipfile.ZipFile(args.archive) as archive:
        if archive.testzip():
            raise SystemExit("Corrupt archive")
        archive.extractall(game)
    with (home / "archives.txt").open("a", encoding="utf-8") as stream:
        stream.write(f"{digest}  {args.archive.name}\n")
    say(f"{args.archive.name} sha256={digest}")


def install(args):
    home, game = paths(args.mod)
    extract(args, home, game)
    run_weidu(home, game, args.tp2, args.language, "install", args.components, args.mod, answers=args.answers)
    verify(args)


def strip(args):
    """Take r3 and EEex out of a fresh clone. Then install one or more mods, then restore."""
    home, game = paths(args.mod)
    log = (game / "WeiDU.log").read_text(encoding="utf-8", errors="replace")
    entries = re.findall(r"^~(.+?)~ #(\d+) #(\d+)", log, re.M)
    groups = {}
    for tp2, language, component in entries:
        groups.setdefault(tp2.replace("\\", "/"), (language, []))[1].append(component)
    if [Path(tp2).stem.lower() for tp2 in groups] != ["eeex", "bg2hd"]:
        raise SystemExit("strip needs a fresh clone: EEex then BG2HD only")
    # Same path as the r3 uninstaller: whole mod in one pass (a component list is quadratic), then vanilla.
    r3, eeex = list(groups)[1], list(groups)[0]
    run_weidu(home, game, r3, groups[r3][0], "uninstall", groups[r3][1], "remove-r3", whole=True)
    subprocess.run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
                    str(game / "bg2hd/tools/bg2hd-steam.ps1"), "-Action", "RestoreVanilla", "-GameRoot", str(game)],
                   cwd=game, stdin=subprocess.DEVNULL, check=True)
    if re.search(r"^~", (game / "WeiDU.log").read_text(encoding="utf-8", errors="replace"), re.M):
        raise SystemExit("WeiDU.log is not empty after the vanilla restore")
    # An install may write over a leftover: give the clone its own copy of every surviving linked asset.
    own = 0
    for path in (game / "iee-assets").rglob("*"):
        if path.is_file() and path.stat().st_nlink > 1:
            private = path.with_name(path.name + ".own")
            shutil.copy2(path, private)
            private.replace(path)
            own += 1
    say(f"{own} leftover linked assets made private")
    (home / "stripped.json").write_text(json.dumps(groups), encoding="utf-8")
    verify(args)


def restore(args):
    """Put EEex then r3 back over the mods, with the r3 components and order of the witness."""
    home, game = paths(args.mod)
    groups = json.loads((home / "stripped.json").read_text(encoding="utf-8"))
    for tp2, (language, components) in groups.items():
        run_weidu(home, game, tp2, language, "install", components, f"install-{Path(tp2).stem}")
    (home / "stripped.json").unlink()
    verify(args)


def rebase(args):
    """Rebuild the clone as mod -> EEex -> r3."""
    strip(args)
    install(args)
    restore(args)


def weidu(args):
    home, game = paths(args.mod)
    action = "install" if args.install else "uninstall"
    run_weidu(home, game, args.tp2, args.language, action,
              args.install or sorted(args.uninstall, key=int, reverse=True), action)
    verify(args)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    for function in (create, install, strip, restore, rebase, weidu, audit, verify):
        command = commands.add_parser(function.__name__)
        command.set_defaults(function=function)
        command.add_argument("mod")
        if function is create:
            command.add_argument("--source", type=Path, default=WITNESS)
        if function in (install, rebase, weidu):
            command.add_argument("--tp2", required=True)
            command.add_argument("--language", type=int, required=True)
        if function in (install, rebase):
            command.add_argument("--archive", type=Path, required=True)
            command.add_argument("--components", nargs="+", required=True)
            command.add_argument("--answers", nargs="*", default=[], help="Lines typed for the questions of the mod")
        if function is weidu:
            group = command.add_mutually_exclusive_group(required=True)
            group.add_argument("--install", nargs="+")
            group.add_argument("--uninstall", nargs="+")
    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
