"""Installe ou retire le prototype 30 fps MGO1 v2 (natifs xBR installes) sur Steam dev.

python pipeline/recipes/creature-interp-30fps-20261214-v1/install.py install <dll-sha256> [run-folder]
python pipeline/recipes/creature-interp-30fps-20261214-v1/install.py stack <dll-sha256> <run-folder>
python pipeline/recipes/creature-interp-30fps-20261214-v1/install.py restore [run-folder]

stack = run empile sur un run deja installe : DLL et cle INI deja actives, seul le catalogue change
(+ shards reconstruits) ; le catalogue actif doit etre le parent du run. restore du run empile remet
le catalogue precedent (et DLL/INI, inchanges) et retire ses shards.

DLL = build de la source suivie (.work/creature-interp-30fps-tracked-20261214-v1/runtime-build).
Feuilles et catalogue = pipeline/scripts/creature_interp_30fps.py (out = ce dossier).
Prerequis : prototype v1 restaure (base dev sdf-ground active).

Change : DLL, INI ([Shaders] EnableCreatureSpriteInterpolation = true),
CreatureSprites-XN.catalog, + 20 nouveaux shards MGO1 (noms SHA, aucun ecrase).
"""
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ["pipeline/scripts", "engine/InfinityEngine-Enhancer/source-patchee/tools"]
import install_renderer_candidate as tx
from workspace_paths import get_path

KEY = "EnableCreatureSpriteInterpolation"
# Run folder produced by creature_interp_30fps.py --out (shards/, report.json, catalog); receipt written there.
_RUN_ARG = 3 if sys.argv[1:2] in (["install"], ["stack"]) else 2
HERE = Path(sys.argv[_RUN_ARG] if len(sys.argv) > _RUN_ARG else ".work/creature-interp-30fps-xbr-mgo1-20261214-v2").resolve()
RECEIPT = HERE / "installation.json"
BASE = json.loads((HERE.parent / "wed-native-mask-sdf-ground-20261214-v1/installation.json").read_bytes())
GAME = get_path("bg2ee_game_root", required=True)
DLL = GAME / "InfinityEngine-Enhancer.dll"
INI = GAME / "InfinityEngine-Enhancer.ini"
SHARDS = GAME / "iee-assets/creature-sprites"
CATALOG = SHARDS / "CreatureSprites-XN.catalog"
BACKUP = GAME / "iee-assets" / f"renderer-before-{HERE.name}"  # one backup per run folder
CANDIDATE = Path(".work/creature-interp-30fps-tracked-20261214-v1/runtime-build") / DLL.name
OUT = HERE


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def copy(src, dst):
    tx.atomic_copy(src, dst, tx.snapshot_file(src))


def install(expected):
    report = json.loads((OUT / "report.json").read_bytes())
    if sha256(DLL) != BASE["installed_sha256"]:
        raise RuntimeError("Steam dev renderer differs from the dev base (sdf-ground)")
    if sha256(CATALOG) != report["parent_catalog_sha256"]:
        raise RuntimeError("Installed catalog differs from the parent used to derive the prototype")
    if sha256(CANDIDATE) != expected.upper():
        raise RuntimeError("Candidate DLL differs from the build")
    if sha256(OUT / CATALOG.name) != report["catalog_sha256"]:
        raise RuntimeError("Derived catalog differs from its report")
    ini_text = INI.read_bytes()
    newline = b"\r\n" if b"\r\n" in ini_text else b"\n"
    anchor = b"[Shaders]" + newline
    if KEY.encode() in ini_text or ini_text.count(anchor) != 1:
        raise RuntimeError("INI already has the key or no single [Shaders] section")
    shards = []
    for row in report["resources"]:
        src = OUT / "shards" / f"CreatureSprites-XN-{row['sha256']}.registry"
        if sha256(src) != row["sha256"]:
            raise RuntimeError(f"Leaf {row['resref']} differs from its report")
        dst = SHARDS / f"CreatureSprites-XN-{row['sha256']}.registry"
        if dst.exists():
            raise RuntimeError(f"Shard already present: {dst.name}")
        shards.append((src, dst))
    tx.ensure_game_stopped(tx.running_game_processes)
    BACKUP.mkdir()
    for path in (DLL, INI, CATALOG):
        copy(path, BACKUP / path.name)
        if sha256(BACKUP / path.name) != sha256(path):
            raise RuntimeError(f"Backup verification failed: {path.name}")
    receipt = {
        "status": "installing",
        "area": "all (MGO1 0xE400 only has intermediate frames)",
        "renderer": "tracked source-patchee = dev base sdf-ground + 30 fps creature interpolation (+ cadence trace off, + log of first intermediate per animation)",
        "method": "Recipe G intermediates computed from the installed xBR x2 natives (no fraction), V10 IEECSZN leaves with annex table; shown on the 2nd presentation of a "
                  "native slot, shifted by half the last actor step",
        "activation": f"{KEY} = true at the top of [Shaders]",
        "base_sha256": BASE["installed_sha256"],
        "previous_sha256": sha256(DLL),
        "previous_ini_sha256": sha256(INI),
        "previous_catalog_sha256": sha256(CATALOG),
        "installed_sha256": expected.upper(),
        "installed_catalog_sha256": report["catalog_sha256"],
        "added_shards": [dst.name for _, dst in shards],
        "backup": f"config://bg2ee_game_root/{BACKUP.relative_to(GAME).as_posix()}",
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    tx.ensure_game_stopped(tx.running_game_processes)
    try:
        for src, dst in shards:  # shards avant le catalogue qui les reference
            copy(src, dst)
            if sha256(dst) != dst.stem.removeprefix("CreatureSprites-XN-"):
                raise RuntimeError(f"Shard copy failed: {dst.name}")
        copy(OUT / CATALOG.name, CATALOG)
        copy(CANDIDATE, DLL)
        INI.write_bytes(ini_text.replace(anchor, anchor + f"{KEY} = true".encode() + newline))
        if sha256(CATALOG) != report["catalog_sha256"] or sha256(DLL) != expected.upper():
            raise RuntimeError("Installed files differ from the prototype")
    except Exception:
        restore()
        raise
    receipt["status"] = "installed-for-user-test"
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Installed DLL {expected[:16]}, catalog {report['catalog_sha256'][:16]}, {len(shards)} shards")


def stack(expected):
    report = json.loads((OUT / "report.json").read_bytes())
    if report.get("status") != "done":
        raise RuntimeError("Run not finished")
    if sha256(DLL) != expected.upper() or f"{KEY} = true".encode() not in INI.read_bytes():
        raise RuntimeError("Interpolation DLL/INI not active: use install first")
    if sha256(CATALOG) != report["parent_catalog_sha256"]:
        raise RuntimeError("Installed catalog is not the parent of this run")
    if sha256(OUT / CATALOG.name) != report["catalog_sha256"]:
        raise RuntimeError("Derived catalog differs from its report")
    shards = []
    for row in report["resources"]:
        if not row.get("rebuilt", True):
            continue
        src = OUT / "shards" / f"CreatureSprites-XN-{row['sha256']}.registry"
        dst = SHARDS / src.name
        if sha256(src) != row["sha256"]:
            raise RuntimeError(f"Shard {row['resref']} differs from its report")
        if not dst.exists():
            shards.append((src, dst))
    tx.ensure_game_stopped(tx.running_game_processes)
    BACKUP.mkdir()
    for path in (DLL, INI, CATALOG):
        copy(path, BACKUP / path.name)
        if sha256(BACKUP / path.name) != sha256(path):
            raise RuntimeError(f"Backup verification failed: {path.name}")
    receipt = {
        "status": "installing",
        "mode": "stack",
        "animations": [a["animation"] for a in report["animations"]],
        "renderer": "unchanged (interpolation DLL already active)",
        "previous_sha256": sha256(DLL),
        "previous_ini_sha256": sha256(INI),
        "previous_catalog_sha256": sha256(CATALOG),
        "installed_sha256": expected.upper(),
        "installed_catalog_sha256": report["catalog_sha256"],
        "added_shards": [dst.name for _, dst in shards],
        "backup": f"config://bg2ee_game_root/{BACKUP.relative_to(GAME).as_posix()}",
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    try:
        for src, dst in shards:
            copy(src, dst)
            if sha256(dst) != dst.stem.removeprefix("CreatureSprites-XN-"):
                raise RuntimeError(f"Shard copy failed: {dst.name}")
        copy(OUT / CATALOG.name, CATALOG)
        if sha256(CATALOG) != report["catalog_sha256"]:
            raise RuntimeError("Installed catalog differs from the run")
    except Exception:
        restore()
        raise
    receipt["status"] = "installed-for-user-test"
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Stacked catalog {report['catalog_sha256'][:16]}, {len(shards)} shards")


def restore():
    receipt = json.loads(RECEIPT.read_bytes())
    tx.ensure_game_stopped(tx.running_game_processes)
    for path in (DLL, INI, CATALOG):
        copy(BACKUP / path.name, path)
    if (sha256(DLL), sha256(INI), sha256(CATALOG)) != (
            receipt["previous_sha256"], receipt["previous_ini_sha256"], receipt["previous_catalog_sha256"]):
        raise RuntimeError("Restore verification failed")
    for name in receipt["added_shards"]:  # shards propres au prototype, absents du catalogue restaure
        (SHARDS / name).unlink(missing_ok=True)
    receipt["status"] = "restored"
    RECEIPT.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("Restored dev base DLL, INI and catalog; prototype shards removed")


if __name__ == "__main__":
    if sys.argv[1:2] == ["install"]:
        install(sys.argv[2])
    elif sys.argv[1:2] == ["stack"]:
        stack(sys.argv[2])
    elif sys.argv[1:2] == ["restore"]:
        restore()
    else:
        raise SystemExit(__doc__)
