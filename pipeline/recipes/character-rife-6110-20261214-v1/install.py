"""Install or restore the complete 0x6110 catalog and its paired Steam dev DLL."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [
    str(ROOT / "pipeline/scripts"),
    str(ROOT / "engine/InfinityEngine-Enhancer/source-patchee/tools"),
]

import install_renderer_candidate as tx
import run_creature_sprite_x2 as registry
from workspace_paths import get_path


RUN = ROOT / ".work/character-rife-6110-complet-20261214-v1"
ASSEMBLED = RUN / "assembled"
TRANSACTIONS = RUN / "steam-dev-transactions"
POINTER = RUN / "steam-dev-installation.json"
CATALOG = "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
DLL = "InfinityEngine-Enhancer.dll"
INI = "InfinityEngine-Enhancer.ini"
ANIMATION = "0x6110"
EXPECTED_DLL = "710490EB01248C895F7FADAEE7EC5321881C058683D02A36BC38AD03862556E0"
CREATURE_NAME = re.compile(
    r"iee-assets/creature-sprites/CreatureSprites-XN(?:-[0-9A-F]{64}\.registry|\.catalog)")
_tx_managed_path = tx.managed_path


def _managed_path(root, name, *, create_parents=False):
    """Extend the shared whitelist (DLL/INI/effects) to the creature catalog and shards."""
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
    prior = load(ROOT / ".work/chfb1g11-rife-6110-steam-dev-20261214-v1/installation.json")
    if report["animation"] != ANIMATION or report["parent_sha256"] != prior["installed_catalog_sha256"]:
        raise tx.TransactionError("Le rapport ne correspond pas au pilote 0x6110 installé.")
    if tx.sha256_file(game / DLL).upper() != prior["installed_sha256"]:
        raise tx.TransactionError("La DLL active ne correspond pas au pilote de marche.")
    ini = tx.snapshot_file(game / INI)
    if b"EnableCreatureSpriteInterpolation = true" not in (game / INI).read_bytes():
        raise tx.TransactionError("L'interpolation des sprites doit être active dans le fichier INI.")

    before = registry.read_sealed_catalog_index(game / CATALOG, report["parent_sha256"])
    catalog = ASSEMBLED / Path(CATALOG).name
    after = registry.read_sealed_catalog_index(catalog, report["catalog_sha256"])
    left = {(r["animation_id"], r["resref"]): r for r in before["directory"]}
    right = {(r["animation_id"], r["resref"]): r for r in after["directory"]}
    changes = {key for key, route in left.items() if right.get(key) != route}
    authorized = {
        (ANIMATION, row["ref"])
        for path in (RUN / "per-shard").glob("*.json")
        if (row := load(path))["output"] is not None
    }
    if (left.keys() != right.keys() or changes != authorized or len(changes) != 627 or
            after["shards"][:len(before["shards"])] != before["shards"] or
            after["components"][:len(before["components"])] != before["components"] or
            [a["animation_id"] for a, b in zip(after["animations"], before["animations"], strict=True)
             if a != b] != [ANIMATION]):
        raise tx.TransactionError("Le delta du catalogue dépasse les 627 routes privées de 0x6110.")
    indices = sorted({right[k]["shard_index"] for k in changes})
    if indices != list(range(len(before["shards"]), len(after["shards"]))):
        raise tx.TransactionError("Les nouvelles feuilles ne correspondent pas aux routes privées.")

    files = []
    for index in indices:
        entry = after["shards"][index]
        name = entry["registry"]
        shard = RUN / "shards" / Path(name).name
        snapshot = tx.snapshot_file(shard)
        if snapshot.sha256.upper() != entry["sha256"] or snapshot.bytes != entry["registry_bytes"]:
            raise tx.TransactionError(f"Feuille divergente : {shard.name}")
        installed = tx.optional_snapshot(tx.managed_path(game, name))
        if installed is not None and installed != snapshot:
            raise tx.TransactionError(f"Collision de contenu dans Steam dev : {name}")
        files.append(tx.CandidateFile(name, shard, snapshot))
    dll = RUN / "runtime/runtime-build" / DLL
    dll_snapshot = tx.validate_dll(dll)
    if dll_snapshot.sha256.upper() != EXPECTED_DLL:
        raise tx.TransactionError("La DLL candidate diffère de la version vérifiée.")
    files += [
        tx.CandidateFile(DLL, dll, dll_snapshot),
        tx.CandidateFile(CATALOG, catalog, tx.snapshot_file(catalog)),
    ]
    return files, report, prior, ini


def install(game):
    tx.ensure_game_stopped(tx.running_game_processes)
    if POINTER.exists():
        raise tx.TransactionError("Un reçu existe déjà pour ce déploiement.")
    files, report, prior, ini = candidate_files(game)
    TRANSACTIONS.mkdir(exist_ok=True)
    receipt, root = tx.prepare_transaction(files, RUN, game, TRANSACTIONS)
    records = receipt["files"]
    pointer = {
        "animation": ANIMATION,
        "catalog_sha256": report["catalog_sha256"],
        "dll_sha256": EXPECTED_DLL,
        "previous_catalog_sha256": report["parent_sha256"],
        "previous_dll_sha256": prior["installed_sha256"],
        "ini_sha256": ini.sha256.upper(),
        "shards": len(files) - 2,
        "receipt": str(root / tx.RECEIPT_NAME),
    }
    tx.write_json_atomic(POINTER, pointer)
    before = {item["name"]: item["before"] for item in records}
    if (before[CATALOG]["sha256"].upper() != pointer["previous_catalog_sha256"] or
            before[DLL]["sha256"].upper() != pointer["previous_dll_sha256"]):
        raise tx.TransactionError("Le catalogue ou la DLL ont changé pendant la préparation.")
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
    print(f"Catalogue {pointer['catalog_sha256'][:16]}, DLL {EXPECTED_DLL[:16]}, 627 feuilles vérifiées.")
    print(f"Reçu : {root / tx.RECEIPT_NAME}")


def restore(game):
    pointer = load(POINTER)
    path = Path(pointer["receipt"]).resolve(strict=True)
    if path.name != tx.RECEIPT_NAME or path.parent.parent != TRANSACTIONS.resolve(strict=True):
        raise tx.TransactionError("Reçu hors du dossier des transactions 0x6110.")
    receipt = tx.load_receipt(path)
    if Path(receipt["game_root"]).resolve(strict=True) != game:
        raise tx.TransactionError("Le reçu utilise une autre installation BG2EE.")
    records = receipt["files"]
    if len(records) != 629 or [entry["name"] for entry in records[-2:]] != [DLL, CATALOG]:
        raise tx.TransactionError("Liste de fichiers de restauration inattendue.")
    for entry in records[:-2]:
        state = tx.state_from_json(entry["installed"], entry["name"])
        if entry["name"] != f"iee-assets/creature-sprites/{registry.catalog_shard_filename(state.sha256.upper())}":
            raise tx.TransactionError("Nom de feuille incohérent dans le reçu.")
    tx.ensure_game_stopped(tx.running_game_processes)
    tx.update_status(receipt, "restoring")
    try:
        tx.restore_files(game, path.parent, records)
    except Exception:
        tx.update_status(receipt, "recovery-required")
        raise
    tx.update_status(receipt, "restored")
    print(f"Catalogue et DLL du pilote de marche restaurés ({pointer['previous_catalog_sha256'][:16]}).")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("install", "restore"))
    args = cli.parse_args()
    game_root = tx.validate_game_root(get_path("bg2ee_game_root", required=True))
    (install if args.action == "install" else restore)(game_root)
