"""Replace the Gate02 movie and sound on Steam dev, preserving the V1 assets."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prepare_media import OUTPUT, PREVIOUS, REPLACED, ROOT, RUN, recipe

digest = recipe["digest"]
EXPECTED_DLL = "fc67a01ddbc9a8ed4f961cd88ec27ec72d428d0bd11ed2cae8d0a00a15b5b534"


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    if re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M):
        raise RuntimeError("Fermer BG2EE et InfinityLoader avant l’installation.")


def verify(folder, expected):
    for name, sha in expected.items():
        if digest(folder / name) != sha:
            raise RuntimeError(f"Empreinte inattendue : {folder / name}")


def main():
    check_game_closed()
    game = recipe["get_path"]("bg2ee_game_root", required=True).resolve(strict=True)
    target = (game / "iee-assets/bridge-transition/AR2800").resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    if not target.is_relative_to(game) or not override.is_relative_to(game):
        raise RuntimeError("Les chemins Steam dev redirigent hors de l’installation.")
    dll = game / "InfinityEngine-Enhancer.dll"
    if digest(dll) != EXPECTED_DLL:
        raise RuntimeError("Le moteur actif diffère du moteur GATE02 validé.")

    v1 = json.loads((PREVIOUS / "media.json").read_bytes())
    v2 = json.loads((RUN / "media.json").read_bytes())
    if (v1["map"] != v2["map"] or v1["assets"].keys() != v2["assets"].keys() or
            {name for name in v1["assets"] if v1["assets"][name] != v2["assets"][name]} != set(REPLACED)):
        raise RuntimeError("Le delta média doit se limiter à la vidéo et au son.")
    verify(override, v2["map"])
    verify(OUTPUT, {name: v2["assets"][name] for name in REPLACED})
    if all(digest(target / name) == v2["assets"][name] for name in REPLACED):
        verify(target, v2["assets"])
        print("AR2800 V2 déjà installé et vérifié.")
        return
    verify(target, v1["assets"])

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR2800-v2-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    for name in REPLACED:
        shutil.copy2(target / name, backup / name)
    verify(backup, {name: v1["assets"][name] for name in REPLACED})

    receipt = backup / "installation.json"
    with TemporaryDirectory(prefix=".ar2800-gate02-v2-", dir=target.parent) as temporary:
        staged = Path(temporary)
        for name in REPLACED:
            shutil.copy2(OUTPUT / name, staged / name)
        verify(staged, {name: v2["assets"][name] for name in REPLACED})
        check_game_closed()
        verify(game, {dll.name: EXPECTED_DLL})
        verify(target, v1["assets"])
        applied = []
        try:
            for name in REPLACED:
                os.replace(staged / name, target / name)
                applied.append(name)
            verify(target, v2["assets"])
            receipt.write_text(json.dumps({
                "status": "installed-pending-gameplay-qa", "area": "AR2800", "object": "GATE02",
                "installed_at_utc": now.isoformat(), "dll_sha256": EXPECTED_DLL,
                "production": RUN.relative_to(ROOT).as_posix(),
                "media_directory": str(target), "assets": v2["assets"], "map": v2["map"],
                "replaced": {name: {"before": v1["assets"][name], "after": v2["assets"][name]}
                             for name in REPLACED},
            }, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            for name in reversed(applied):
                shutil.copy2(backup / name, staged / name)
                os.replace(staged / name, target / name)
            raise
    print(receipt)


if __name__ == "__main__":
    main()
