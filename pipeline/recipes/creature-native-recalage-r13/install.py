"""Install a validated native-frame recalage using the creature-pack transaction."""
import argparse
from pathlib import Path
import runpy


root = Path(__file__).resolve().parents[3]
pack = runpy.run_path(str(root / "pipeline/recipes/creature-rife-monster-pack-20261215-v1/install.py"))
tx = pack["tx"]


def candidate_files(game, run, parent):
    report = pack["load"](run / "catalog.json")
    catalog_name = pack["CATALOG"]
    catalog = run / Path(catalog_name).name
    active_catalog = tx.snapshot_file(game / catalog_name)
    if report["parent_catalog_sha256"] != parent or active_catalog.sha256.upper() != parent:
        raise tx.TransactionError("Catalogue Steam dev différent du catalogue parent attendu.")
    ini = tx.snapshot_file(game / pack["INI"])
    settings = (game / pack["INI"]).read_bytes()
    for key in (b"EnableCreatureSpriteUpscaleTest", b"EnableCreatureSpriteInterpolation"):
        if key + b" = true" not in settings:
            raise tx.TransactionError(f"Option Steam dev désactivée : {key.decode()}")
    index = pack["registry"].read_sealed_catalog_index(catalog, report["catalog_sha256"])
    by_digest = {item["sha256"]: item for item in index["shards"]}
    files = []
    present = 0
    produced = set(report["corrected"].values())
    reused = set(report["updated_routes"].values()) - produced
    for digest in sorted(reused):
        entry = by_digest[digest]
        name = entry["registry"]
        installed = tx.snapshot_file(tx.managed_path(game, name))
        if installed.sha256.upper() != digest or installed.bytes != entry["registry_bytes"]:
            raise tx.TransactionError(f"Feuille partagée divergente dans Steam dev : {name}")
    for digest in sorted(produced):
        entry = by_digest[digest]
        name = entry["registry"]
        sheet = run / "shards" / Path(name).name
        snapshot = tx.snapshot_file(sheet)
        if snapshot.sha256.upper() != digest or snapshot.bytes != entry["registry_bytes"]:
            raise tx.TransactionError(f"Feuille divergente : {sheet.name}")
        installed = tx.optional_snapshot(tx.managed_path(game, name))
        if installed is None:
            files.append(tx.CandidateFile(name, sheet, snapshot))
        elif installed == snapshot:
            present += 1
        else:
            raise tx.TransactionError(f"Feuille Steam dev divergente : {name}")
    files.append(tx.CandidateFile(catalog_name, catalog, tx.snapshot_file(catalog)))
    return files, report, ini, present


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "restore"))
    parser.add_argument("--run", type=Path, default=root / ".work/clua-sprites-r13/monster-layered-full-v1")
    parser.add_argument("--expected-dll", default="E93E164D8F913909C030C4A86E5EFD124B1B6E2C96C110D3E01D7D263044C45C",
                        help="SHA-256 of the DLL installed alongside the parent catalogue.")
    args = parser.parse_args()
    expected_dll = args.expected_dll.upper()
    game = tx.validate_game_root(pack["get_path"]("bg2ee_game_root", required=True))
    run = args.run.resolve(strict=True)
    parent = pack["load"](run / "catalog.json")["parent_catalog_sha256"]
    if args.action == "restore":
        pack["restore"](game, run, parent)
        raise SystemExit(0)
    dll = tx.snapshot_file(game / pack["DLL"])
    if dll.sha256.upper() != expected_dll:
        raise tx.TransactionError("DLL Steam dev différente de la DLL r13 attendue.")
    pack["install"].__globals__.update(candidate_files=candidate_files, REQUIRED_DLL=expected_dll)
    pack["install"](game, run, parent)
    if tx.snapshot_file(game / pack["DLL"]) != dll:
        raise tx.TransactionError("La DLL a changé pendant l'installation.")
