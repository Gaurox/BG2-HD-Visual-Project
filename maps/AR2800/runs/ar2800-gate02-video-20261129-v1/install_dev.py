"""Install the Gate02 player and media on Steam dev with renderer rollback."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prepare_media import AREA, OBJECT, OUTPUT, ROOT, RUN, digest, get_path

DLL = "InfinityEngine-Enhancer.dll"
MEDIA = {"open.mp4", "open.wav", "closed.bgra", "open.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Fermer BG2EE et InfinityLoader avant l’installation.")


def verify_files(folder, expected):
    for name, sha in expected.items():
        require(digest(folder / name) == sha, f"Fichier différent : {folder / name}")


def install(build, expected_live):
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    live = game / DLL
    base = (game / "iee-assets/bridge-transition").resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    require(base.is_relative_to(game) and override.is_relative_to(game),
            "Les chemins Steam dev redirigent hors de l’installation.")
    target = base / AREA
    report = json.loads((RUN / "media.json").read_bytes())
    require(set(report["assets"]) == MEDIA, "Inventaire média inattendu.")
    ini = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", ini, re.I | re.M),
            "EnableBridgeTransitionPreview est désactivé.")
    verify_files(override, report["map"])
    verify_files(OUTPUT, report["assets"])
    before, candidate = digest(live), digest(build)
    if before == candidate and target.is_dir():
        verify_files(target, report["assets"])
        print("AR2800 déjà installé et vérifié.")
        return
    require(before == expected_live.lower(), "Le moteur actif a changé pendant la préparation.")
    require(not target.exists(), f"Un dossier média existe déjà : {target}")

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR2800-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved_dll = backup / DLL
    shutil.copy2(live, saved_dll)
    require(digest(saved_dll) == before, "La sauvegarde du moteur diffère.")
    receipt = backup / "installation.json"

    with TemporaryDirectory(prefix=".ar2800-gate02-", dir=game) as temporary:
        staged = Path(temporary)
        staged_dll = staged / DLL
        staged_media = staged / AREA
        staged_media.mkdir()
        shutil.copy2(build, staged_dll)
        require(digest(staged_dll) == candidate, "La copie intermédiaire du moteur diffère.")
        for name in MEDIA:
            shutil.copy2(OUTPUT / name, staged_media / name)
        verify_files(staged_media, report["assets"])
        check_game_closed()
        require(digest(live) == before, "Le moteur actif a changé pendant la copie.")
        verify_files(override, report["map"])
        staged_media.rename(target)
        try:
            os.replace(staged_dll, live)
            require(digest(live) == candidate, "Le moteur installé diffère.")
            verify_files(target, report["assets"])
            receipt.write_text(json.dumps({
                "status": "installed-pending-gameplay-qa", "area": AREA, "object": OBJECT,
                "installed_at_utc": now.isoformat(), "game": str(game),
                "production": RUN.relative_to(ROOT).as_posix(),
                "dll": {"before": before, "after": candidate},
                "media_directory": str(target), "assets": report["assets"], "map": report["map"],
            }, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            if not staged_dll.exists():
                shutil.copy2(saved_dll, staged_dll)
                os.replace(staged_dll, live)
            target.rename(staged_media)
            raise
    print(receipt)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("--expected-live", required=True)
    args = parser.parse_args()
    install(args.renderer, args.expected_live)
