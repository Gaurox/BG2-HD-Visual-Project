"""Install the AR2100 shaft transition on the active Steam BG2EE development installation."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from prepare_media import AREA, ROOT, RUN, digest, get_path


DLL = "InfinityEngine-Enhancer.dll"
MEDIA = {"close.mp4", "close.wav", "open.bgra", "closed.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR2100")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    parser.add_argument("--expected-live", required=True)
    args = parser.parse_args()
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    ini = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", ini, re.I | re.M),
            "EnableBridgeTransitionPreview is disabled")
    report = json.loads((RUN / "media.json").read_bytes())
    require(set(report["assets"]) == MEDIA, "Unexpected media inventory")
    media_root = (game / "iee-assets/bridge-transition").resolve(strict=True)
    require(media_root.is_relative_to(game), "Media directory redirects outside Steam dev")
    media = media_root / AREA
    override = (game / "override").resolve(strict=True)
    require(override.is_relative_to(game), "Override redirects outside Steam dev")
    script = override / f"{AREA}.BCS"
    renderer = game / DLL
    before = args.expected_live.lower()
    after = digest(args.renderer)
    script_before = report["script"]["stock_sha256"]
    script_after = report["script"]["sha256"]
    require(digest(renderer) == before, "The live renderer changed since the candidate build was selected")
    require(not media.exists(), f"Existing media would be replaced: {media}")
    require(not script.exists() or digest(script) == script_before, "Existing area script differs from stock")
    for name, sha256 in report["map"].items():
        require(digest(override / name) == sha256, f"Installed map differs: {name}")

    now = datetime.now(timezone.utc)
    backups = ROOT / "backups/bridge-transition"
    backups.mkdir(parents=True, exist_ok=True)
    backup = backups / now.strftime("AR2100-%Y%m%dT%H%M%S%fZ")
    backup.mkdir()
    saved_renderer = backup / DLL
    shutil.copy2(renderer, saved_renderer)
    require(digest(saved_renderer) == before, "Invalid renderer backup")
    saved_script = None
    if script.exists():
        saved_script = backup / script.name
        shutil.copy2(script, saved_script)
        require(digest(saved_script) == script_before, "Invalid area-script backup")

    with tempfile.TemporaryDirectory(prefix=".ar2100-trap-", dir=game) as tmp:
        stage = Path(tmp)
        staged_media = stage / AREA
        staged_media.mkdir()
        staged_renderer = stage / DLL
        staged_script = stage / script.name
        shutil.copy2(args.renderer, staged_renderer)
        shutil.copy2(RUN / script.name, staged_script)
        require(digest(staged_renderer) == after, "Invalid staged renderer")
        require(digest(staged_script) == script_after, "Invalid staged area script")
        for name, sha256 in report["assets"].items():
            staged = staged_media / name
            shutil.copy2(RUN / AREA / name, staged)
            require(digest(staged) == sha256, f"Invalid staged media: {name}")

        check_game_closed()
        require(digest(renderer) == before, "Live renderer changed during staging")
        expected_script = script_before if saved_script else None
        require((digest(script) if script.exists() else None) == expected_script,
                "Live area script changed during staging")
        media_moved = renderer_replaced = script_replaced = False
        try:
            staged_media.rename(media)
            media_moved = True
            os.replace(staged_renderer, renderer)
            renderer_replaced = True
            os.replace(staged_script, script)
            script_replaced = True
            require(digest(renderer) == after, "Installed renderer differs from candidate")
            require(digest(script) == script_after, "Installed area script differs from candidate")
            for name, sha256 in report["assets"].items():
                require(digest(media / name) == sha256, f"Installed media differs: {name}")
            for name, sha256 in report["map"].items():
                require(digest(override / name) == sha256, f"Installed map changed: {name}")
        except BaseException:
            if script_replaced:
                if saved_script:
                    shutil.copy2(saved_script, staged_script)
                    os.replace(staged_script, script)
                else:
                    script.unlink()
            if renderer_replaced:
                shutil.copy2(saved_renderer, staged_renderer)
                os.replace(staged_renderer, renderer)
            if media_moved:
                media.rename(staged_media)
            raise

    receipt = backup / "installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-gameplay-qa",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "area": AREA,
        "object": report["object"],
        "production": RUN.relative_to(ROOT).as_posix(),
        "renderer": {"before": before, "after": after},
        "script": {"path": str(script), "before": expected_script, "after": script_after},
        "media_directory": str(media),
        "assets": report["assets"],
        "map": report["map"],
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
