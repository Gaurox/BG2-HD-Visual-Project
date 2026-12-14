"""Steam dev only: install or restore the 30 fps Character pack catalog, its new sheets and the pack DLL.

Not the release installer. Requires the game and InfinityLoader closed, the 0x6110 complete catalog 1A4D001D… and its
DLL 710490EB… active. Replaced native sheets stay on disk (the catalog no longer routes them), so restore only puts
back the catalog and the DLL and removes the added sheets.
  py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/install.py install|restore
install-dll / restore-dll swap only the DLL, pack DLL 4EF8275D… <-> limits DLL 42A1C683… (parser guards raised for
every creature, 2026-12-14), on top of the installed pack catalog. Run restore-dll before restore.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts"), str(ROOT / "engine/InfinityEngine-Enhancer/source-patchee/tools")]

import install_renderer_candidate as tx  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RUN = ROOT / ".work/character-rife-pack-20261215-v1"
ASSEMBLED = RUN / "assembled"
TRANSACTIONS = RUN / "steam-dev-transactions"
POINTER = RUN / "steam-dev-installation.json"
CATALOG = "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
DLL = "InfinityEngine-Enhancer.dll"
INI = "InfinityEngine-Enhancer.ini"
PARENT_CATALOG = "1A4D001D4B363AF5C9A9FC5EC33A726E6192CA07EF3C948696857F38FC20ED4E"
PARENT_DLL = "710490EB01248C895F7FADAEE7EC5321881C058683D02A36BC38AD03862556E0"
PACK_DLL = "4EF8275D4755F6B1A96B256E0E1736C3E5F9FA31CE9ED8C0F335B90BA2E64BC9"
LIMITS_DLL = "42A1C68345208E10E6C7D1BB519F01B9C38244907B6A62DBBA7A63D8287B1892"
PACK_CATALOG = "7A981B137E1E72A9AFF068FBCE7DC12CA24A7B5081F13BEF7808DDA4A48A668F"
DLL_TRANSACTIONS = RUN / "steam-dev-dll-transactions"
DLL_POINTER = RUN / "steam-dev-dll-installation.json"
CREATURE_NAME = re.compile(
    r"iee-assets/creature-sprites/CreatureSprites-XN(?:-[0-9A-F]{64}\.registry|\.catalog)")
_tx_managed_path = tx.managed_path


def _managed_path(root, name, *, create_parents=False):
    """Extend the shared whitelist (DLL/INI/effects) to the creature catalog and sheets."""
    if not CREATURE_NAME.fullmatch(name):
        return _tx_managed_path(root, name, create_parents=create_parents)
    relative = PurePosixPath(name)
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if current.exists():
            if current.is_symlink() or not current.is_dir():
                raise tx.TransactionError(f"répertoire géré non sûr : {current}")
        elif create_parents:
            current.mkdir()
    return current / relative.name


tx.managed_path = _managed_path


def load(path):
    return json.loads(path.read_bytes())


def candidate_files(game):
    report = load(ASSEMBLED / "report.json")
    if report["parent_sha256"] != PARENT_CATALOG or report["required_dll"] != PACK_DLL:
        raise tx.TransactionError("Le rapport d'assemblage ne correspond pas à ce déploiement.")
    if tx.sha256_file(game / CATALOG).upper() != PARENT_CATALOG:
        raise tx.TransactionError("Le catalogue actif n'est pas le catalogue 0x6110 complet attendu.")
    if tx.sha256_file(game / DLL).upper() != PARENT_DLL:
        raise tx.TransactionError("La DLL active n'est pas la DLL 0x6110 attendue.")
    ini = tx.snapshot_file(game / INI)
    if b"EnableCreatureSpriteInterpolation = true" not in (game / INI).read_bytes():
        raise tx.TransactionError("L'interpolation des sprites doit être active dans le fichier INI.")
    catalog = ASSEMBLED / Path(CATALOG).name
    index = registry.read_sealed_catalog_index(catalog, report["catalog_sha256"])
    files, present = [], 0
    for entry in index["shards"]:
        name = entry["registry"]
        target = tx.managed_path(game, name)
        installed = tx.optional_snapshot(target)
        if installed is not None:
            if installed.sha256.upper() != entry["sha256"] or installed.bytes != entry["registry_bytes"]:
                raise tx.TransactionError(f"Feuille installée divergente : {name}")
            present += 1
            continue
        sheet = RUN / "shards" / Path(name).name
        snapshot = tx.snapshot_file(sheet)
        if snapshot.sha256.upper() != entry["sha256"] or snapshot.bytes != entry["registry_bytes"]:
            raise tx.TransactionError(f"Feuille du pack divergente : {sheet.name}")
        files.append(tx.CandidateFile(name, sheet, snapshot))
    if len(files) != report["components_new"]:
        raise tx.TransactionError(f"{len(files)} feuilles à ajouter, {report['components_new']} attendues.")
    dll = RUN / "runtime/runtime-build" / DLL
    dll_snapshot = tx.validate_dll(dll)
    if dll_snapshot.sha256.upper() != PACK_DLL:
        raise tx.TransactionError("La DLL candidate diffère de la version sondée.")
    files += [tx.CandidateFile(DLL, dll, dll_snapshot), tx.CandidateFile(CATALOG, catalog, tx.snapshot_file(catalog))]
    return files, report, ini, present


def install(game):
    tx.ensure_game_stopped(tx.running_game_processes)
    if POINTER.exists():
        raise tx.TransactionError("Un reçu existe déjà pour ce déploiement.")
    files, report, ini, present = candidate_files(game)
    TRANSACTIONS.mkdir(exist_ok=True)
    receipt, root = tx.prepare_transaction(files, RUN, game, TRANSACTIONS)
    records = receipt["files"]
    pointer = dict(catalog_sha256=report["catalog_sha256"], dll_sha256=PACK_DLL,
                   previous_catalog_sha256=PARENT_CATALOG, previous_dll_sha256=PARENT_DLL,
                   ini_sha256=ini.sha256.upper(), added_sheets=len(files) - 2, sheets_already_present=present,
                   receipt=str(root / tx.RECEIPT_NAME))
    tx.write_json_atomic(POINTER, pointer)
    tx.ensure_game_stopped(tx.running_game_processes)
    try:
        tx.install_files(receipt, game, root, records)
        if tx.snapshot_file(game / INI) != ini:
            raise tx.TransactionError("Le fichier INI a changé pendant la transaction.")
    except Exception:
        try:
            tx.ensure_game_stopped(tx.running_game_processes)
            tx.restore_files(game, root, records)
            tx.update_status(receipt, "rolled-back")
        except Exception:
            tx.update_status(receipt, "recovery-required")
            raise
        raise
    print(f"Catalogue {report['catalog_sha256'][:16]}, DLL {PACK_DLL[:16]}, {len(files) - 2} feuilles ajoutées, "
          f"{present} déjà présentes.")
    print(f"Reçu : {root / tx.RECEIPT_NAME}")


def restore(game):
    if DLL_POINTER.exists():
        raise tx.TransactionError("DLL des limites installée : lancer d'abord restore-dll.")
    pointer = load(POINTER)
    path = Path(pointer["receipt"]).resolve(strict=True)
    if path.name != tx.RECEIPT_NAME or path.parent.parent != TRANSACTIONS.resolve(strict=True):
        raise tx.TransactionError("Reçu hors du dossier des transactions du pack.")
    receipt = tx.load_receipt(path)
    if Path(receipt["game_root"]).resolve(strict=True) != game:
        raise tx.TransactionError("Le reçu utilise une autre installation BG2EE.")
    records = receipt["files"]
    if len(records) != pointer["added_sheets"] + 2 or [e["name"] for e in records[-2:]] != [DLL, CATALOG]:
        raise tx.TransactionError("Liste de fichiers de restauration inattendue.")
    tx.ensure_game_stopped(tx.running_game_processes)
    tx.update_status(receipt, "restoring")
    try:
        tx.restore_files(game, path.parent, records)
    except Exception:
        tx.update_status(receipt, "recovery-required")
        raise
    tx.update_status(receipt, "restored")
    print(f"Catalogue 0x6110 complet et DLL restaurés ({PARENT_CATALOG[:16]}, {PARENT_DLL[:16]}).")


def install_dll(game):
    tx.ensure_game_stopped(tx.running_game_processes)
    if DLL_POINTER.exists():
        raise tx.TransactionError("Un reçu existe déjà pour la DLL des limites.")
    if tx.sha256_file(game / CATALOG).upper() != PACK_CATALOG:
        raise tx.TransactionError("Le catalogue actif n'est pas celui du pack.")
    if tx.sha256_file(game / DLL).upper() != PACK_DLL:
        raise tx.TransactionError("La DLL active n'est pas la DLL du pack.")
    ini = tx.snapshot_file(game / INI)
    dll = RUN / "runtime-limits/runtime-build" / DLL
    snapshot = tx.validate_dll(dll)
    if snapshot.sha256.upper() != LIMITS_DLL:
        raise tx.TransactionError("La DLL candidate diffère de la version sondée.")
    DLL_TRANSACTIONS.mkdir(exist_ok=True)
    receipt, root = tx.prepare_transaction([tx.CandidateFile(DLL, dll, snapshot)], RUN, game, DLL_TRANSACTIONS)
    records = receipt["files"]
    tx.write_json_atomic(DLL_POINTER, dict(dll_sha256=LIMITS_DLL, previous_dll_sha256=PACK_DLL,
                                           catalog_sha256=PACK_CATALOG, ini_sha256=ini.sha256.upper(),
                                           receipt=str(root / tx.RECEIPT_NAME)))
    tx.ensure_game_stopped(tx.running_game_processes)
    try:
        tx.install_files(receipt, game, root, records)
        if tx.snapshot_file(game / INI) != ini:
            raise tx.TransactionError("Le fichier INI a changé pendant la transaction.")
    except Exception:
        try:
            tx.ensure_game_stopped(tx.running_game_processes)
            tx.restore_files(game, root, records)
            tx.update_status(receipt, "rolled-back")
        except Exception:
            tx.update_status(receipt, "recovery-required")
            raise
        raise
    print(f"DLL {LIMITS_DLL[:16]} installée sur le catalogue {PACK_CATALOG[:16]}.")
    print(f"Reçu : {root / tx.RECEIPT_NAME}")


def restore_dll(game):
    pointer = load(DLL_POINTER)
    path = Path(pointer["receipt"]).resolve(strict=True)
    if path.name != tx.RECEIPT_NAME or path.parent.parent != DLL_TRANSACTIONS.resolve(strict=True):
        raise tx.TransactionError("Reçu hors du dossier des transactions DLL.")
    receipt = tx.load_receipt(path)
    if Path(receipt["game_root"]).resolve(strict=True) != game:
        raise tx.TransactionError("Le reçu utilise une autre installation BG2EE.")
    records = receipt["files"]
    if [e["name"] for e in records] != [DLL]:
        raise tx.TransactionError("Liste de fichiers de restauration inattendue.")
    tx.ensure_game_stopped(tx.running_game_processes)
    tx.update_status(receipt, "restoring")
    try:
        tx.restore_files(game, path.parent, records)
    except Exception:
        tx.update_status(receipt, "recovery-required")
        raise
    tx.update_status(receipt, "restored")
    DLL_POINTER.replace(DLL_POINTER.with_name(f"{DLL_POINTER.stem}-restored-{path.parent.name}.json"))
    print(f"DLL du pack restaurée ({PACK_DLL[:16]}).")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action", choices=("install", "restore", "install-dll", "restore-dll"))
    args = cli.parse_args()
    game_root = tx.validate_game_root(get_path("bg2ee_game_root", required=True))
    dict(install=install, restore=restore, **{"install-dll": install_dll, "restore-dll": restore_dll})[args.action](
        game_root)
