"""Build the AR0700 ambush on top of the dev collapse, using stock resources."""

import argparse
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np

from prepare_dev_transition import FRAMES, HEIGHT, ROOT, WIDTH, patch_script, smooth


MELEE = (
    ("HD70M1", "CSTHIEF2", 2552, 900, "S"),
    ("HD70M2", "CSTHIEF3", 2517, 939, "E"),
    ("HD70M3", "CSTHIEF2", 2597, 935, "W"),
    ("HD70M4", "CSTHIEF3", 2560, 972, "N"),
)
RANGED = (
    ("CSThief1", 2740, 1009, "NW", True),
    ("CSThief2", 2678, 1043, "NW", False),
    ("CSThief3", 2579, 1075, "N", False),
    ("CSThief4", 2488, 1078, "NE", True),
    ("CSGayl", 2671, 1101, "NW", False),
)


def staged_thief(stock, name):
    creature = bytearray(stock)
    if creature[:8] != b"CRE V1.0":
        raise ValueError(f"{name}: unexpected creature format")
    flags = struct.unpack_from("<I", creature, 0x10)[0]
    # Keep the death pose until the cutscene removes it under the smoke.
    struct.pack_into("<II", creature, 0x10, (flags | 4) & ~2, 0)
    struct.pack_into("<I", creature, 0x1C, 0)  # Gold.
    creature[0x280:0x2A0] = name.encode("ascii").ljust(32, b"\0")
    items, count = struct.unpack_from("<II", creature, 0x2BC)
    for index in range(count):
        offset = items + index * 20 + 16
        flags = struct.unpack_from("<I", creature, offset)[0]
        struct.pack_into("<I", creature, offset, flags | 8)
    return creature


def make_spell(template, casting_time, opcode, parameter, duration=0, resource=b"", names=b"\xff" * 8):
    ability_offset = struct.unpack_from("<I", template, 0x64)[0]
    spell = bytearray(template[:0x72] + template[ability_offset:ability_offset + 40] + bytes(48))
    spell[0x08:0x10] = names
    spell[0x10:0x1C] = bytes(12)  # No completion sound or hostile spell flags.
    struct.pack_into("<I", spell, 0x34, 1)
    struct.pack_into("<IHIHH", spell, 0x64, 0x72, 1, 0x9A, 0, 0)
    spell[0x72 + 0x0C:0x72 + 0x0E] = bytes((5, 1))  # Self, one target.
    struct.pack_into("<HHH", spell, 0x72 + 0x0E, 0, 1, casting_time)
    struct.pack_into("<5H", spell, 0x72 + 0x1E, 1, 0, 0, 0, 1)
    struct.pack_into("<HBBIIBBI", spell, 0x9A, opcode, 2, 0, 0, parameter,
                     0 if duration else 1, 0, duration)
    spell[0x9A + 18] = 100
    spell[0x9A + 20:0x9A + 28] = resource.ljust(8, b"\0")
    return spell


def opening():
    actions = ['SetCutSceneBreakable(FALSE)']
    actions.extend(f'CreateCreature("{name}",[{x}.{y}],{face})' for name, _, x, y, face in MELEE)
    for name, _, _, _, had_bow in RANGED:
        if not had_bow:
            actions.extend((
                f'GiveItemCreate("BOW01","{name}",1,0,0)',
                f'GiveItemCreate("AROW01","{name}",20,0,0)',
                f'XEquipItem("BOW01","{name}",SLOT_WEAPON1,EQUIP)',
                f'XEquipItem("AROW01","{name}",SLOT_AMMO0,EQUIP)',
            ))
        actions.append(f'ActionOverride("{name}",EquipRanged())')
    actions.extend((
        'ApplySpellRES("HD70WRD","CSIren")',
        'SetGlobal("HDPROM","AR0700",3)',
        'FadeFromColor([40.0],0)',
        'SmallWait(5)',
    ))
    for name in [row[0] for row in MELEE] + [row[0] for row in RANGED]:
        actions.append(f'ActionOverride("{name}",AttackReevaluate("CSIren",135))')
    actions.extend(('Wait(2)', 'StartCutSceneEx("HD70AMB",FALSE)'))
    return actions


def cast_and_handoff():
    actions = [
        'CutSceneId("CSIren")',
        'ForceSpellRES("HD70CST",Myself)',
    ]
    for name, *_ in MELEE + RANGED:
        actions.append(f'ClearActions("{name}")')
    actions.extend((
        'SetGlobal("HDPROM","AR0700",4)',
        'CreateVisualEffect("SPCOMEX1",[2557.935])',
    ))
    actions.extend(f'Kill("{name}")' for name, *_ in MELEE)
    actions.append('Wait(3)')
    actions.extend(f'ActionOverride("{name}",DestroySelf())' for name, *_ in MELEE)
    for name, x, y, face, had_bow in RANGED:
        actions.append(f'ActionOverride("{name}",DestroyItem("AROW01"))')
        if had_bow:
            actions.extend((
                f'GiveItemCreate("AROW01","{name}",20,0,0)',
                f'XEquipItem("AROW01","{name}",SLOT_AMMO0,EQUIP)',
                f'ActionOverride("{name}",EquipRanged())',
            ))
        else:
            actions.extend((
                f'ActionOverride("{name}",DestroyItem("BOW01"))',
                f'ActionOverride("{name}",EquipMostDamagingMelee())',
            ))
        actions.extend((
            f'ActionOverride("{name}",JumpToPoint([{x}.{y}]))',
            f'ActionOverride("{name}",Face({face}))',
        ))
    actions.extend((
        'Wait(5)',
        'SetGlobal("HDPROM","AR0700",2)',
        'MoveViewPoint([2576.908],INSTANT)',
        'StartCutSceneEx("Cut01a",FALSE)',
    ))
    return actions


def strengthen_smoke(source, destination):
    base = np.frombuffer(source.read_bytes(), np.uint8).reshape(FRAMES, HEIGHT, WIDTH)
    y, x = np.ogrid[:HEIGHT, :WIDTH]
    x = 1616 + 4 * x
    y = 112 + 4 * y
    coverage = smooth(2462, 2490, x) * (1.0 - smooth(2618, 2646, x))
    coverage = coverage * smooth(844, 864, y) * (1.0 - smooth(1004, 1024, y))
    frames = np.arange(FRAMES)[:, None, None]
    # Keep complete foreground coverage around the four bodies when the
    # native 3-second wait expires. The terrain pass uses the same video.
    density = smooth(36, 57, frames) * (1.0 - smooth(83, 101, frames))
    added = np.rint(255 * density * coverage).astype(np.uint8)
    destination.write_bytes(np.maximum(base, added).tobytes())


def build(run, weidu, smoke):
    sys.path.insert(0, str(ROOT / "pipeline" / "scripts"))
    import bg2lib

    game = Path(bg2lib.GAME_DIR)
    bifs, resources = bg2lib.load_key()
    index = {(name.upper(), kind): locator for name, kind, locator in resources}

    def stock(name, extension, kind):
        override = game / "override" / f"{name}.{extension}"
        if override.exists():
            return override.read_bytes()
        return bg2lib.resolve_resource(bifs, index[name, kind])[0]

    def format_actions(actions):
        return "".join(f"    {action}\n" for action in actions)

    run.mkdir(parents=True, exist_ok=True)
    vanilla = run / "prior-script"
    vanilla.mkdir(exist_ok=True)
    patch_script(vanilla / "AR0700", incantation=True, large_impact=True)
    args = [str(weidu), "--game", str(game), "--tlkin", str(game / "lang/fr_FR/dialog.tlk"), "--noautoupdate"]
    subprocess.run(args + ["--out", str(vanilla), "CUT01.BCS"], cwd=vanilla, check=True)
    previous = (vanilla / "CUT01.BAF").read_text(encoding="latin-1")
    prefix, delimiter, _ = previous.partition('    SetGlobal("HDPROM","AR0700",3)')
    if not delimiter:
        raise ValueError("CUT01 opening cue missing from base cutscene")
    (run / "CUT01.BAF").write_text(prefix + format_actions(opening()) + "END\n", encoding="latin-1")
    header = "IF\n  True()\nTHEN\n  RESPONSE #100\n"
    (run / "HD70AMB.BAF").write_text(header + format_actions(cast_and_handoff()) + "END\n", encoding="ascii")
    for name in ("CUT01", "HD70AMB"):
        subprocess.run(args + ["--out", str(run), f"{name}.BAF"], cwd=run, check=True)
        if not (run / f"{name}.BCS").is_file():
            raise RuntimeError(f"WeiDU did not compile {name}")

    for name, base, *_ in MELEE:
        (run / f"{name}.CRE").write_bytes(staged_thief(stock(base, "CRE", 1009), name))
    template = stock("SPWI304", "SPL", 1006)
    # Native Invocation casting graphics and duration. The end effect removes
    # only a nonexistent effect from itself. The actual impact stays scripted.
    power_word_name = stock("SPIN757", "SPL", 1006)[0x08:0x10]
    (run / "HD70CST.SPL").write_bytes(
        make_spell(template, 8, 321, 0, resource=b"HD70CST", names=power_word_name)
    )
    # Block opcode 12 from weapons until any in-flight arrows have arrived.
    (run / "HD70WRD.SPL").write_bytes(make_spell(template, 0, 101, 12, duration=12))
    strengthen_smoke(smoke, run / "smoke.alpha")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("weidu", type=Path, help="Path to weidu.exe")
    parser.add_argument("smoke", type=Path, help="Original AR0700 smoke.alpha")
    args = parser.parse_args()
    build(args.run.resolve(), args.weidu.resolve(), args.smoke.resolve())
