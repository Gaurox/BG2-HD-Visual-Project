"""Install the AR1514 transition on Steam dev, with backup and rollback."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from prepare_media import AREA, MEDIA, ROOT, RUN, WORK, digest, get_path

DLL = "InfinityEngine-Enhancer.dll"
NEW_RENDERER = WORK / "native" / DLL
BASELINE = "e75ffaddec129179b2a293a789e5c64623193d9ae04a900f052f0fdc2ae2aa37"
ASSETS = {"open.mp4", "close.mp4", "open.wav", "close.wav", "open.bgra", "closed.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR1514")


def checked_copy(source, target, sha):
    shutil.copy2(source, target)
    require(digest(target) == sha, f"Copied file differs: {target}")


def main():
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    report = json.loads((RUN / "media.json").read_bytes())
    require(report["area"] == AREA and set(report["assets"]) == ASSETS, "Unexpected media manifest")
    settings = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", settings, re.I | re.M),
            "EnableBridgeTransitionPreview is disabled")
    override = (game / "override").resolve(strict=True)
    media_root = (game / "iee-assets/bridge-transition").resolve(strict=True)
    require(override.is_relative_to(game) and media_root.is_relative_to(game), "Path redirects outside Steam dev")
    media, renderer = media_root / AREA, game / DLL
    require(not media.exists(), f"Existing media would be replaced: {media}")
    before, after = digest(renderer), digest(NEW_RENDERER)
    require(before == BASELINE, "Installed renderer differs from the inspected Steam dev baseline")

    def check_map():
        for name, sha in report["map"].items():
            require(digest(override / name) == sha, f"Installed map differs: {name}")

    check_map()
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR1514-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved_renderer = backup / DLL
    checked_copy(renderer, saved_renderer, before)

    with tempfile.TemporaryDirectory(prefix=".ar1514-trap-", dir=game) as tmp:
        stage = Path(tmp)
        staged_media, staged_renderer = stage / AREA, stage / DLL
        staged_media.mkdir()
        checked_copy(NEW_RENDERER, staged_renderer, after)
        for name, sha in report["assets"].items():
            checked_copy(MEDIA / name, staged_media / name, sha)

        check_game_closed()
        check_map()
        require(digest(renderer) == before and not media.exists(), "Steam dev changed during staging")
        staged_media.rename(media)
        renderer_replaced = False
        try:
            os.replace(staged_renderer, renderer)
            renderer_replaced = True
            require(digest(renderer) == after, "Installed renderer differs")
            for name, sha in report["assets"].items():
                require(digest(media / name) == sha, f"Installed media differs: {name}")
            check_map()
        except BaseException:
            if renderer_replaced:
                checked_copy(saved_renderer, staged_renderer, before)
                os.replace(staged_renderer, renderer)
            media.rename(staged_media)
            raise

    receipt = backup / "installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-gameplay-qa", "installed_at_utc": now.isoformat(),
        "game": str(game), "area": AREA, "object": report["object"],
        "production": RUN.relative_to(ROOT).as_posix(),
        "renderer": {"before": before, "after": after},
        "media_directory": str(media), "assets": report["assets"], "map": report["map"],
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
