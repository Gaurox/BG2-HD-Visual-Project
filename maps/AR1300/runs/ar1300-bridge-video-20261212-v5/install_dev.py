"""Install the v5 AR1300 BRIDGE01 media (MiniMax_H3_00551_) on Steam dev, with backup."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path

FILES = (
    "BRIDGE01-classic-2048-audio.mp4",
    "BRIDGE01-classic-2048-reverse.mp4",
    "BRIDGE01-classic-2048-closed.bgra",
    "BRIDGE01-classic-2048-open.bgra",
    "BRIDGE01-pregraded-2048.alpha",
    "BRIDGE01-classic-audio.wav",
    "BRIDGE01-close.wav",
)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    if re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M):
        raise RuntimeError("Close BG2EE and InfinityLoader before replacing media")


def main():
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    live = game / "iee-assets" / "bridge-transition"
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    assets = {}
    for name in FILES:
        source = RUN / "bridge-transition" / name
        before = digest(live / name)
        shutil.copy2(live / name, backup / name)
        assert digest(backup / name) == before
        assets[name] = {"before": before, "after": digest(source)}
    check_game_closed()
    for name in FILES:
        temp = live / (name + ".v5tmp")
        shutil.copy2(RUN / "bridge-transition" / name, temp)
        os.replace(temp, live / name)
        assert digest(live / name) == assets[name]["after"]
    receipt = backup / "installation-v5.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-user-qa",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "media_directory": str(live),
        "source_video": "maps/AR1300/animations/BRIDGE01/sources/MiniMax_H3_00551_/MiniMax_H3_00551_.mp4",
        "dll_night_lighting": "commit 414267b26 (installed DLL 855FC194...)",
        "assets": assets,
    }, indent=2) + "\n", encoding="utf-8")
    (RUN / "install-receipt-path.txt").write_text(str(receipt) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
