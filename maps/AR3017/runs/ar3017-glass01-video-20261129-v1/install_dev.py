"""Install the Carston developer candidate and preserve the prior renderer."""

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
MEDIA = {"open.mp4", "closed.bgra", "open.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR3017")


def install(build, expected_live):
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    live = game / DLL
    base = (game / "iee-assets/bridge-transition").resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    require(base.is_relative_to(game) and override.is_relative_to(game),
            "Steam development data paths redirect outside the game")
    target = base / AREA
    report = json.loads((RUN / "media.json").read_bytes())
    require(set(report["assets"]) == MEDIA, "Unexpected AR3017 media inventory")
    ini = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", ini, re.I | re.M),
            "EnableBridgeTransitionPreview is disabled")

    def verify_map():
        for name, sha in report["map"].items():
            require(digest(override / name) == sha, f"Installed terrain differs: {name}")

    verify_map()
    candidate = digest(build)
    before = digest(live)
    if before == candidate and target.is_dir():
        for name, sha in report["assets"].items():
            require(digest(target / name) == sha, f"Installed media differs: {name}")
        print("AR3017 candidate already installed and verified")
        return
    require(before == expected_live.lower(), "The active renderer changed since candidate preparation")
    require(not target.exists(), f"Existing AR3017 media would be replaced: {target}")

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR3017-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved = backup / DLL
    shutil.copy2(live, saved)
    require(digest(saved) == before, "Renderer backup differs")

    with TemporaryDirectory(prefix=".ar3017-glass01-", dir=game) as temp:
        staged_dll = Path(temp) / DLL
        staged_media = Path(temp) / AREA
        staged_media.mkdir()
        shutil.copy2(build, staged_dll)
        require(digest(staged_dll) == candidate, "Staged renderer differs")
        for name, sha in report["assets"].items():
            file = staged_media / name
            shutil.copy2(OUTPUT / name, file)
            require(digest(file) == sha, f"Staged media differs: {name}")
        check_game_closed()
        require(digest(live) == before, "Live renderer changed during staging")
        verify_map()

        staged_media.rename(target)
        try:
            os.replace(staged_dll, live)
            require(digest(live) == candidate, "Installed renderer differs")
            for name, sha in report["assets"].items():
                require(digest(target / name) == sha, f"Installed media differs: {name}")
            receipt = backup / "installation.json"
            receipt.write_text(json.dumps({
                "status": "installed-pending-gameplay-qa", "area": AREA, "object": OBJECT,
                "installed_at_utc": now.isoformat(), "game": str(game),
                "production": RUN.relative_to(ROOT).as_posix(),
                "dll": {"before": before, "after": candidate},
                "media_directory": str(target), "assets": report["assets"], "map": report["map"],
            }, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            if not staged_dll.exists():
                shutil.copy2(saved, staged_dll)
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
