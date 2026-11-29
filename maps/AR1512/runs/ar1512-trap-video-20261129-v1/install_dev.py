"""Install the AR1512 transition on Steam dev, with backup and rollback."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from prepare_media import AREA, MEDIA, ROOT, RUN, SCRIPT, WORK, digest, get_path

DLL = "InfinityEngine-Enhancer.dll"
NEW_RENDERER = WORK / "native" / DLL
ASSETS = {"open.mp4", "close.mp4", "open.wav", "close.wav", "open.bgra", "closed.bgra", "matte.alpha"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR1512")


def optional_digest(path):
    return digest(path) if path.exists() else None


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
    media, script, renderer = media_root / AREA, override / SCRIPT, game / DLL
    require(not media.exists(), f"Existing media would be replaced: {media}")
    script_before = optional_digest(script)
    require(script_before in {None, report["script"]["stock_sha256"]}, "Installed PPCRUS1 differs from stock")
    before, after = digest(renderer), digest(NEW_RENDERER)
    require(before == "dbf3f48ddce06cafa6eecb8567ccfa53d4cfcf6008bcf3715a489bb74f2b82a0",
            "Live renderer differs from the baseline inspected for this development run")

    def check_map():
        for name, sha in report["map"].items():
            require(digest(override / name) == sha, f"Installed map differs: {name}")

    check_map()
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR1512-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved_renderer = backup / DLL
    checked_copy(renderer, saved_renderer, before)
    saved_script = backup / SCRIPT
    if script_before:
        checked_copy(script, saved_script, script_before)

    with tempfile.TemporaryDirectory(prefix=".ar1512-trap-", dir=game) as tmp:
        stage = Path(tmp)
        staged_media, staged_script, staged_renderer = stage / AREA, stage / SCRIPT, stage / DLL
        staged_media.mkdir()
        checked_copy(NEW_RENDERER, staged_renderer, after)
        checked_copy(RUN / SCRIPT, staged_script, report["script"]["sha256"])
        for name, sha in report["assets"].items():
            checked_copy(MEDIA / name, staged_media / name, sha)

        check_game_closed()
        check_map()
        require(digest(renderer) == before and optional_digest(script) == script_before and not media.exists(),
                "Steam dev changed during staging")
        media_moved = renderer_replaced = script_replaced = False
        try:
            staged_media.rename(media)
            media_moved = True
            os.replace(staged_renderer, renderer)
            renderer_replaced = True
            os.replace(staged_script, script)
            script_replaced = True
            require(digest(renderer) == after and digest(script) == report["script"]["sha256"],
                    "Installed renderer or script differs")
            for name, sha in report["assets"].items():
                require(digest(media / name) == sha, f"Installed media differs: {name}")
            check_map()
        except BaseException:
            if script_replaced:
                if script_before:
                    checked_copy(saved_script, staged_script, script_before)
                    os.replace(staged_script, script)
                else:
                    script.unlink()
            if renderer_replaced:
                checked_copy(saved_renderer, staged_renderer, before)
                os.replace(staged_renderer, renderer)
            if media_moved:
                media.rename(staged_media)
            raise

    receipt = backup / "installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-gameplay-qa", "installed_at_utc": now.isoformat(),
        "game": str(game), "area": AREA, "object": report["object"],
        "production": RUN.relative_to(ROOT).as_posix(),
        "renderer": {"before": before, "after": after},
        "script": {"path": str(script), "before": script_before, "after": report["script"]["sha256"]},
        "media_directory": str(media), "assets": report["assets"], "map": report["map"],
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
