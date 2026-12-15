"""Steam dev only: install or restore the 30 fps non-Character creature pack (catalog + new sheets, DLL unchanged).

Not the release installer. Requires the game and InfinityLoader closed, the Character pack catalog 7A981B13… and the
startup-shell DLL 3E13264B… active, interpolation enabled in the INI. Replaced native sheets stay on disk (the catalog
no longer routes them), so restore only puts back the catalog and removes the added sheets.
  py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/install.py install|restore [--run DIR] [--parent SHA]
A later lot (e.g. the troll hold fix) installs on top of the pack with --run <lot> --parent 1448BA96…; restore its
lot before restoring the pack.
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

RUN_DEFAULT = ROOT / ".work/creature-rife-monster-pack-20261215-v1"
CATALOG = "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
DLL = "InfinityEngine-Enhancer.dll"
INI = "InfinityEngine-Enhancer.ini"
PARENT_CATALOG = "7A981B137E1E72A9AFF068FBCE7DC12CA24A7B5081F13BEF7808DDA4A48A668F"
REQUIRED_DLL = "3E13264B3AEC5D0EC87E64C0908B3C3E70C1B3CC43B7BD8363A384AB85325022"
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


def candidate_files(game, run, parent):
    report = load(run / "catalog.json")
    if report["parent_catalog_sha256"] != parent:
        raise tx.TransactionError("Le catalogue produit ne descend pas du catalogue attendu.")
    if tx.sha256_file(game / CATALOG).upper() != parent:
        raise tx.TransactionError("Le catalogue actif n'est pas le catalogue du pack Character attendu.")
    if tx.sha256_file(game / DLL).upper() != REQUIRED_DLL:
        raise tx.TransactionError("La DLL active n'est pas la DLL startup shell attendue.")
    ini = tx.snapshot_file(game / INI)
    if b"EnableCreatureSpriteInterpolation = true" not in (game / INI).read_bytes():
        raise tx.TransactionError("L'interpolation des sprites doit être active dans le fichier INI.")
    catalog = run / Path(CATALOG).name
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
        sheet = run / "shards" / Path(name).name
        snapshot = tx.snapshot_file(sheet)
        if snapshot.sha256.upper() != entry["sha256"] or snapshot.bytes != entry["registry_bytes"]:
            raise tx.TransactionError(f"Feuille du pack divergente : {sheet.name}")
        files.append(tx.CandidateFile(name, sheet, snapshot))
    files.append(tx.CandidateFile(CATALOG, catalog, tx.snapshot_file(catalog)))
    return files, report, ini, present


def install(game, run, parent):
    pointer_path = run / "steam-dev-installation.json"
    tx.ensure_game_stopped(tx.running_game_processes)
    if pointer_path.exists():
        raise tx.TransactionError("Un reçu existe déjà pour ce déploiement.")
    files, report, ini, present = candidate_files(game, run, parent)
    transactions = run / "steam-dev-transactions"
    transactions.mkdir(exist_ok=True)
    receipt, root = tx.prepare_transaction(files, run, game, transactions)
    records = receipt["files"]
    tx.write_json_atomic(pointer_path, dict(catalog_sha256=report["catalog_sha256"],
                                            previous_catalog_sha256=parent, dll_sha256=REQUIRED_DLL,
                                            ini_sha256=ini.sha256.upper(), added_sheets=len(files) - 1,
                                            sheets_already_present=present, receipt=str(root / tx.RECEIPT_NAME)))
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
    print(f"Catalogue {report['catalog_sha256'][:16]}, {len(files) - 1} feuilles ajoutées, {present} déjà présentes.")
    print(f"Reçu : {root / tx.RECEIPT_NAME}")


def restore(game, run, parent):
    pointer_path = run / "steam-dev-installation.json"
    pointer = load(pointer_path)
    transactions = run / "steam-dev-transactions"
    path = Path(pointer["receipt"]).resolve(strict=True)
    if path.name != tx.RECEIPT_NAME or path.parent.parent != transactions.resolve(strict=True):
        raise tx.TransactionError("Reçu hors du dossier des transactions du pack.")
    receipt = tx.load_receipt(path)
    if Path(receipt["game_root"]).resolve(strict=True) != game:
        raise tx.TransactionError("Le reçu utilise une autre installation BG2EE.")
    records = receipt["files"]
    if len(records) != pointer["added_sheets"] + 1 or records[-1]["name"] != CATALOG:
        raise tx.TransactionError("Liste de fichiers de restauration inattendue.")
    tx.ensure_game_stopped(tx.running_game_processes)
    tx.update_status(receipt, "restoring")
    try:
        tx.restore_files(game, path.parent, records)
    except Exception:
        tx.update_status(receipt, "recovery-required")
        raise
    tx.update_status(receipt, "restored")
    pointer_path.replace(pointer_path.with_name(f"steam-dev-installation-restored-{path.parent.name}.json"))
    print(f"Catalogue précédent restauré ({pointer['previous_catalog_sha256'][:16]}).")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action", choices=("install", "restore"))
    cli.add_argument("--run", default=str(RUN_DEFAULT))
    cli.add_argument("--parent", default=PARENT_CATALOG, help="catalog that must be active (lot installed on top)")
    args = cli.parse_args()
    game_root = tx.validate_game_root(get_path("bg2ee_game_root", required=True))
    (install if args.action == "install" else restore)(game_root, Path(args.run), args.parent.upper())
