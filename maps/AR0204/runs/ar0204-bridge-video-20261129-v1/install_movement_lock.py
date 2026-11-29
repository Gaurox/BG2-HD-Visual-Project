"""Install the movement-lock DLL over the accepted AR0204 dev build."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import tempfile

from install_dev import BUILD, DLL_NAME, ROOT, check_game_closed, digest, get_path, require


PREVIOUS = ROOT / "backups/bridge-transition/20261129T123405065358Z/ar0204-installation.json"


def main():
    check_game_closed()
    previous = json.loads(PREVIOUS.read_bytes())
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    require(game == Path(previous["game"]).resolve(strict=True), "Unexpected Steam development root")
    live = game / DLL_NAME
    before = previous["dll"]["after"]
    after = digest(BUILD)
    require(before != after, "New renderer has not been built")
    require(digest(live) == before, "Live DLL differs from the accepted AR0204 renderer")
    media = Path(previous["media_directory"])
    for name, sha in previous["assets"].items():
        require(digest(media / name) == sha, f"Accepted asset differs: {name}")
    for name, sha in previous["map"].items():
        require(digest(game / name) == sha, f"Accepted map differs: {name}")

    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("%Y%m%dT%H%M%S%fZ")
    backup.mkdir()
    saved = backup / DLL_NAME
    shutil.copy2(live, saved)
    require(digest(saved) == before, "Backup differs from the accepted DLL")
    with tempfile.TemporaryDirectory(prefix=".ar0204-movement-", dir=game) as temporary:
        staged = Path(temporary) / DLL_NAME
        shutil.copy2(BUILD, staged)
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
    receipt = backup / "ar0204-movement-installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-user-qa",
        "area": "AR0204",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "scope": "bridge movement lock",
        "previous_installation": PREVIOUS.relative_to(ROOT).as_posix(),
        "dll": {"before": before, "after": after},
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
