"""Install only the VINE 3 media and candidate DLL on Steam dev."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from prepare_media import AREA, OUTPUT, ROOT, RUN, digest, get_path

DLL = "InfinityEngine-Enhancer.dll"
BUILD = RUN / DLL
MEDIA = {"open.mp4", "open.wav", "closed.bgra", "open.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR2806")


def main():
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    live = game / DLL
    base = (game / "iee-assets/bridge-transition").resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    require(base.is_relative_to(game) and override.is_relative_to(game),
            "Steam development data paths redirect outside the game")
    target = base / AREA
    report = json.loads((RUN / "media.json").read_bytes())
    require(set(report["assets"]) == MEDIA, "Unexpected AR2806 media inventory")
    ini = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", ini, re.I | re.M),
            "EnableBridgeTransitionPreview is disabled")
    for name, sha in report["map"].items():
        require(digest(override / name) == sha, f"Installed terrain differs: {name}")
    after = digest(BUILD)
    before = digest(live)
    if target.is_dir() and before == after:
        if all((target / n).is_file() and digest(target / n) == sha for n, sha in report["assets"].items()):
            print("AR2806 candidate already installed and verified")
            return
    require(not target.exists(), f"Existing AR2806 media would be replaced: {target}")

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR2806-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved = backup / DLL
    shutil.copy2(live, saved)
    require(digest(saved) == before, "Renderer backup differs")

    with TemporaryDirectory(prefix=".ar2806-vine3-", dir=game) as temp:
        stage = Path(temp)
        staged_dll = stage / DLL
        staged_media = stage / AREA
        staged_media.mkdir()
        shutil.copy2(BUILD, staged_dll)
        require(digest(staged_dll) == after, "Staged DLL differs")
        for name, sha in report["assets"].items():
            file = staged_media / name
            shutil.copy2(OUTPUT / name, file)
            require(digest(file) == sha, f"Staged media differs: {name}")
        check_game_closed()
        require(digest(live) == before, "Live DLL changed during staging")
        for name, sha in report["map"].items():
            require(digest(override / name) == sha, f"Terrain changed during staging: {name}")

        installed_media = installed_dll = False
        try:
            staged_media.rename(target)
            installed_media = True
            os.replace(staged_dll, live)
            installed_dll = True
            require(digest(live) == after, "Installed DLL differs")
            for name, sha in report["assets"].items():
                require(digest(target / name) == sha, f"Installed media differs: {name}")
            receipt = backup / "installation.json"
            receipt.write_text(json.dumps({
                "status": "installed-pending-gameplay-qa", "area": AREA, "object": "VINE 3",
                "installed_at_utc": now.isoformat(), "game": str(game),
                "production": RUN.relative_to(ROOT).as_posix(),
                "dll": {"before": before, "after": after},
                "media_directory": str(target), "assets": report["assets"], "map": report["map"],
            }, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            if installed_dll:
                shutil.copy2(saved, staged_dll)
                os.replace(staged_dll, live)
            if installed_media:
                target.rename(staged_media)
            raise
    print(receipt)


if __name__ == "__main__":
    main()
