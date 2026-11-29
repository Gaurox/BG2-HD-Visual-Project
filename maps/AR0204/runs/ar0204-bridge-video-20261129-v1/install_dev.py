"""Install only the AR0204 test media and its renderer on Steam dev."""

from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile


RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path


DLL_NAME = "InfinityEngine-Enhancer.dll"
BUILD = ROOT / ".tmp/ar0204-bridge-video-20261129-v1/native/Release" / DLL_NAME
BASE_DLL = "39e406d8b3c301c90f26051a24d0dbacfc452086bf3d58d3b4bd64d553ef81b6"
MEDIA_NAMES = {"open.mp4", "close.mp4", "open.wav", "close.wav", "start.bgra", "end.bgra", "matte.alpha"}
PRIMARY = {2328, 2329, 2330, 2393, 2394, 2395, 2458, 2459, 2460, 2523, 2524}
SECONDARY = set(range(4020, 4031))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(condition, text):
    if not condition:
        raise RuntimeError(text)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing the AR0204 test")


def check_wed(path):
    data = path.read_bytes()
    unpack = struct.unpack_from
    require(data[:8] == b"WED V1.3", "Unexpected AR0204.WED format")
    _, count, overlays, _, doors, indices = unpack("<6I", data, 8)
    columns, rows, resref, _, _, cells, lookup = unpack("<HH8sHHII", data, overlays)
    require(resref.rstrip(b"\0") == b"AR0204", "Unexpected AR0204 base TIS")
    for index in range(count):
        name, _, start, length, *_ = unpack("<8s5H2I", data, doors + 26 * index)
        if name == b"BRIDGE01":
            changed_cells = set(unpack(f"<{length}H", data, indices + 2 * start))
            break
    else:
        raise RuntimeError("BRIDGE01 missing from installed AR0204.WED")
    primary, secondary = set(), set()
    for index in range(columns * rows):
        first, num, second, flags = unpack("<HHhB", data, cells + 10 * index)
        variants = set(unpack(f"<{num}H", data, lookup + 2 * first))
        if index in changed_cells:
            require(num == 1 and flags == 0, f"Unexpected bridge tile flags at {index}")
            primary.update(variants)
            secondary.add(second)
        else:
            require(not (variants | {second}) & (PRIMARY | SECONDARY),
                    f"Bridge tile is also drawn at non-bridge cell {index}")
    require(primary == PRIMARY and secondary == SECONDARY, "Installed WED differs from renderer")


def main():
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    live_dll = game / DLL_NAME
    ini = game / "InfinityEngine-Enhancer.ini"
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$",
                      ini.read_text(encoding="utf-8-sig"), re.I | re.M), "Bridge preview is disabled")
    require(digest(live_dll) == BASE_DLL, "Live DLL differs from the approved Steam development base")
    wed = game / "override/AR0204.WED"
    tis = game / "override/AR0204.TIS"
    check_wed(wed)
    map_hashes = {str(path.relative_to(game)): digest(path) for path in (wed, tis)}
    media_root = game / "iee-assets/bridge-transition"
    require(media_root.resolve(strict=True) == media_root, "Unexpected redirection of live media")
    live_media = media_root / "AR0204"
    require(not live_media.exists(), f"AR0204 media already exists at {live_media}")
    expected = json.loads((RUN / "media.json").read_bytes())["assets"]
    require(set(expected) == MEDIA_NAMES, "Unexpected media inventory")
    dll_hash = digest(BUILD)
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("%Y%m%dT%H%M%S%fZ")
    backup.mkdir()
    saved_dll = backup / DLL_NAME
    shutil.copy2(live_dll, saved_dll)
    require(digest(saved_dll) == BASE_DLL, "Backup DLL differs from live DLL")

    with tempfile.TemporaryDirectory(prefix=".ar0204-bridge-", dir=game) as tmp:
        stage = Path(tmp)
        staged_dll = stage / DLL_NAME
        staged_media = stage / "AR0204"
        staged_media.mkdir()
        shutil.copy2(BUILD, staged_dll)
        require(digest(staged_dll) == dll_hash, "Staged DLL hash differs")
        for name, sha in expected.items():
            shutil.copy2(RUN / "AR0204" / name, staged_media / name)
            require(digest(staged_media / name) == sha, f"Staged media differs: {name}")
        check_game_closed()
        require(digest(live_dll) == BASE_DLL, "Live DLL changed during staging")
        media_moved = dll_replaced = False
        try:
            staged_media.rename(live_media)
            media_moved = True
            os.replace(staged_dll, live_dll)
            dll_replaced = True
            require(digest(live_dll) == dll_hash, "DLL verification failed")
            for name, sha in expected.items():
                require(digest(live_media / name) == sha, f"Live media differs: {name}")
            for path, sha in map_hashes.items():
                require(digest(game / path) == sha, f"Live map changed during installation: {path}")
        except BaseException:
            if dll_replaced:
                shutil.copy2(saved_dll, staged_dll)
                os.replace(staged_dll, live_dll)
            if media_moved:
                live_media.rename(staged_media)
            raise

    receipt = backup / "ar0204-installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-user-qa",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "dll": {"before": BASE_DLL, "after": dll_hash},
        "assets": expected,
        "map": map_hashes,
        "media_directory": str(live_media),
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
