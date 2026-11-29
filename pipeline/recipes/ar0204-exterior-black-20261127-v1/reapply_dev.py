"""Reapply the approved AR0204 alpha pages after reinstalling an older dev build."""

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys


RECIPE = Path(__file__).resolve().parent
ROOT = RECIPE.parents[2]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from inject_build import (
    TransactionError, atomic_copy, ensure_game_stopped, running_game_processes,
    snapshot_file, validate_game_root, write_json_atomic,
)
from workspace_paths import get_path


SOURCE = ROOT / "maps/AR0204/runs/ar0204-exterior-black-20261127-v1/05_build"


def main():
    proof = json.loads((RECIPE / "verification.json").read_bytes())
    game, override = validate_game_root(get_path("bg2ee_game_root", required=True))
    for name in ("AR0204.WED", "AR0204.TIS"):
        if snapshot_file(override / name).sha256 != proof["preserved"][name].upper():
            raise TransactionError(f"Agencement AR0204 divergent : {name}")
    changes = {}
    for name, hashes in proof["files"].items():
        if not re.fullmatch(r"A0204\d{2}\.PVRZ", name):
            raise TransactionError(f"Page AR0204 inattendue : {name}")
        before = snapshot_file(override / name)
        after = snapshot_file(SOURCE / name)
        if after.sha256 != hashes["after"].upper():
            raise TransactionError(f"Source approuvée divergente : {name}")
        if before == after:
            continue
        if before.sha256 != hashes["before"].upper():
            raise TransactionError(f"Page installée inconnue : {name}")
        changes[name] = (before, after)
    if not changes:
        print("AR0204 : les 18 pages approuvées sont déjà installées.")
        return

    ensure_game_stopped(running_game_processes)
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/maps" / ("ar0204-exterior-" + now.strftime("%Y%m%dT%H%M%S%fZ"))
    backup.mkdir(parents=True)
    for name, (before, _) in changes.items():
        atomic_copy(override / name, backup / name, before)
    ensure_game_stopped(running_game_processes)
    applied = []
    try:
        for name, (before, after) in changes.items():
            if snapshot_file(override / name) != before:
                raise TransactionError(f"Page modifiée pendant la préparation : {name}")
            atomic_copy(SOURCE / name, override / name, after)
            applied.append(name)
        for name, hashes in proof["files"].items():
            if snapshot_file(override / name).sha256 != hashes["after"].upper():
                raise TransactionError(f"Vérification finale échouée : {name}")
        receipt = backup / "reapply.json"
        write_json_atomic(receipt, {
            "status": "installed",
            "wed": "AR0204",
            "game": str(game),
            "installed_at_utc": now.isoformat(),
            "source": SOURCE.relative_to(ROOT).as_posix(),
            "files": {name: proof["files"][name] for name in changes},
        })
    except BaseException:
        for name in reversed(applied):
            atomic_copy(backup / name, override / name, changes[name][0])
        raise
    print(f"AR0204 : {len(applied)} pages rétablies et vérifiées. {receipt}")


if __name__ == "__main__":
    main()
