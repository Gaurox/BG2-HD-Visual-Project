"""Install the AR0204 framing renderer over the accepted movement lock."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile


RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
VIDEO_RUN = RUN.parent / "ar0204-bridge-video-20261129-v1"
MOVEMENT = ROOT / "backups/bridge-transition/20261129T124514696908Z/ar0204-movement-installation.json"


def main():
    base = runpy.run_path(str(VIDEO_RUN / "install_dev.py"))
    check_game_closed, digest, require = (base[name] for name in ("check_game_closed", "digest", "require"))
    check_game_closed()
    movement = json.loads(MOVEMENT.read_bytes())
    video = json.loads((ROOT / movement["previous_installation"]).read_bytes())
    game = base["get_path"]("bg2ee_game_root", required=True).resolve(strict=True)
    require(game == Path(movement["game"]).resolve(strict=True), "Unexpected Steam development root")
    live = game / base["DLL_NAME"]
    build = base["BUILD"]
    before, after = movement["dll"]["after"], digest(build)
    require(before != after and digest(live) == before, "Unexpected live or candidate DLL")
    for name, sha in video["assets"].items():
        require(digest(Path(video["media_directory"]) / name) == sha, f"Accepted asset differs: {name}")
    for name, sha in video["map"].items():
        require(digest(game / name) == sha, f"Accepted map differs: {name}")

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("%Y%m%dT%H%M%S%fZ")
    backup.mkdir()
    saved = backup / live.name
    shutil.copy2(live, saved)
    require(digest(saved) == before, "Backup differs from accepted DLL")
    with tempfile.TemporaryDirectory(prefix=".ar0204-framing-", dir=game) as temporary:
        staged = Path(temporary) / live.name
        shutil.copy2(build, staged)
        require(digest(staged) == after, "Staged DLL verification failed")
        check_game_closed()
        require(digest(live) == before, "Live DLL changed during staging")
        os.replace(staged, live)
        try:
            require(digest(live) == after, "Installed DLL verification failed")
        except BaseException:
            shutil.copy2(saved, staged)
            os.replace(staged, live)
            raise
    receipt = backup / "ar0204-framing-installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-user-qa",
        "area": "AR0204",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "scope": "native HUD hide and 420ms camera pan before bridge playback at current zoom",
        "previous_installation": MOVEMENT.relative_to(ROOT).as_posix(),
        "dll": {"before": before, "after": after},
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
