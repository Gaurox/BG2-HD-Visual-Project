"""Steam dev only: install or restore the startup-shell DLL and the InfinityLoader startup log.

Not the release installer. The startup shell (src/iee/startup_shell.cpp) takes over the duties of the removed
BG2HD-Splash.exe shim: banner, hidden loader console, beta crash watcher, game icons and taskbar identity, single
instance. InfinityLoader.ini gets LogFile=InfinityLoader-startup.log (the shim used to capture that log).
Requires the game closed, Baldur.exe = InfinityLoader.exe, and the limits DLL 42A1C683... active.
  py -3.11 -B pipeline/recipes/startup-shell-20261215-v1/install.py install|restore
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts"), str(ROOT / "engine/InfinityEngine-Enhancer/source-patchee/tools")]

import install_renderer_candidate as tx  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RUN = ROOT / ".work/startup-shell-20261215-v1"
TRANSACTIONS = RUN / "steam-dev-transactions"
POINTER = RUN / "steam-dev-installation.json"
DLL = "InfinityEngine-Enhancer.dll"
LOADER_INI = "InfinityLoader.ini"
PREVIOUS_DLL = "42A1C68345208E10E6C7D1BB519F01B9C38244907B6A62DBBA7A63D8287B1892"
SHELL_DLL = "3E13264B3AEC5D0EC87E64C0908B3C3E70C1B3CC43B7BD8363A384AB85325022"
LOG_LINE = "LogFile=InfinityLoader-startup.log"
_tx_managed_path = tx.managed_path


def _managed_path(root, name, *, create_parents=False):
    """Extend the shared whitelist (DLL/INI/effects) to InfinityLoader.ini at the game root."""
    if name != LOADER_INI:
        return _tx_managed_path(root, name, create_parents=create_parents)
    return root / PurePosixPath(name).name


tx.managed_path = _managed_path


def loader_ini_candidate(game):
    text = (game / LOADER_INI).read_bytes().decode("utf-8")
    lines = text.splitlines(keepends=True)
    hits = [i for i, line in enumerate(lines) if line.strip().startswith("LogFile=")]
    if len(hits) != 1:
        raise tx.TransactionError("InfinityLoader.ini : une seule clé LogFile attendue.")
    newline = "\r\n" if lines[hits[0]].endswith("\r\n") else "\n"
    lines[hits[0]] = LOG_LINE + newline
    candidate = RUN / LOADER_INI
    candidate.write_bytes("".join(lines).encode("utf-8"))
    return candidate


def install(game):
    tx.ensure_game_stopped(tx.running_game_processes)
    if POINTER.exists():
        raise tx.TransactionError("Un reçu existe déjà pour ce déploiement.")
    if tx.sha256_file(game / DLL).upper() != PREVIOUS_DLL:
        raise tx.TransactionError("La DLL active n'est pas la DLL des limites attendue.")
    if tx.sha256_file(game / "Baldur.exe") != tx.sha256_file(game / "InfinityLoader.exe"):
        raise tx.TransactionError("Baldur.exe doit être une copie d'InfinityLoader.exe.")
    dll = RUN / "runtime-build" / DLL
    snapshot = tx.validate_dll(dll)
    if snapshot.sha256.upper() != SHELL_DLL:
        raise tx.TransactionError("La DLL candidate diffère de la version testée.")
    RUN.mkdir(exist_ok=True)
    ini = loader_ini_candidate(game)
    files = [tx.CandidateFile(DLL, dll, snapshot), tx.CandidateFile(LOADER_INI, ini, tx.snapshot_file(ini))]
    TRANSACTIONS.mkdir(exist_ok=True)
    receipt, root = tx.prepare_transaction(files, RUN, game, TRANSACTIONS)
    records = receipt["files"]
    tx.write_json_atomic(POINTER, dict(dll_sha256=SHELL_DLL, previous_dll_sha256=PREVIOUS_DLL,
                                       receipt=str(root / tx.RECEIPT_NAME)))
    tx.ensure_game_stopped(tx.running_game_processes)
    try:
        tx.install_files(receipt, game, root, records)
    except Exception:
        try:
            tx.ensure_game_stopped(tx.running_game_processes)
            tx.restore_files(game, root, records)
            tx.update_status(receipt, "rolled-back")
        except Exception:
            tx.update_status(receipt, "recovery-required")
            raise
        raise
    print(f"DLL {SHELL_DLL[:16]} et {LOG_LINE} installés.")
    print(f"Reçu : {root / tx.RECEIPT_NAME}")


def restore(game):
    pointer = json.loads(POINTER.read_bytes())
    path = Path(pointer["receipt"]).resolve(strict=True)
    if path.name != tx.RECEIPT_NAME or path.parent.parent != TRANSACTIONS.resolve(strict=True):
        raise tx.TransactionError("Reçu hors du dossier des transactions.")
    receipt = tx.load_receipt(path)
    if Path(receipt["game_root"]).resolve(strict=True) != game:
        raise tx.TransactionError("Le reçu utilise une autre installation BG2EE.")
    records = receipt["files"]
    if [e["name"] for e in records] != [DLL, LOADER_INI]:
        raise tx.TransactionError("Liste de fichiers de restauration inattendue.")
    tx.ensure_game_stopped(tx.running_game_processes)
    tx.update_status(receipt, "restoring")
    try:
        tx.restore_files(game, path.parent, records)
    except Exception:
        tx.update_status(receipt, "recovery-required")
        raise
    tx.update_status(receipt, "restored")
    POINTER.replace(POINTER.with_name(f"{POINTER.stem}-restored-{path.parent.name}.json"))
    print(f"DLL des limites ({PREVIOUS_DLL[:16]}) et InfinityLoader.ini restaurés.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action", choices=("install", "restore"))
    args = cli.parse_args()
    game_root = tx.validate_game_root(get_path("bg2ee_game_root", required=True))
    (install if args.action == "install" else restore)(game_root)
