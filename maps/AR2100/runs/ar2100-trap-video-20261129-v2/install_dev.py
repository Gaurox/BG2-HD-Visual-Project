"""Replace the verified T1 Steam dev installation with the matched T2 build."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from prepare_media import AREA, OUTPUT, PREVIOUS, ROOT, RUN, digest, recipe

def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Close BG2EE and InfinityLoader before installing AR2100")


def main():
    renderer_source = Path(sys.argv[1]).resolve(strict=True)
    previous_receipt = json.loads(Path(sys.argv[2]).read_bytes())
    previous = json.loads((PREVIOUS / "media.json").read_bytes())
    candidate = json.loads((RUN / "media.json").read_bytes())
    require(previous_receipt["production"] == PREVIOUS.relative_to(ROOT).as_posix(),
            "Installation receipt is not for the previous AR2100 run")
    require(previous_receipt["assets"] == previous["assets"] and previous["map"] == candidate["map"],
            "The new and previous runs do not share the expected map contract")

    check_game_closed()
    game = recipe["get_path"]("bg2ee_game_root", required=True).resolve(strict=True)
    require(Path(previous_receipt["game"]).resolve() == game, "Development installation differs")
    override = (game / "override").resolve(strict=True)
    media = (game / "iee-assets/bridge-transition" / AREA).resolve(strict=True)
    require(override.is_relative_to(game) and media.is_relative_to(game), "Game directory redirects outside Steam dev")
    renderer = game / "InfinityEngine-Enhancer.dll"
    script = override / "AR2100.BCS"
    live = {renderer: previous_receipt["renderer"]["after"], script: previous["script"]["sha256"]}
    live.update({media / name: sha for name, sha in previous["assets"].items()})
    sources = {renderer: (renderer_source, digest(renderer_source)),
               script: (RUN / script.name, candidate["script"]["sha256"])}
    sources.update({media / name: (OUTPUT / name, sha) for name, sha in candidate["assets"].items()})
    require(live.keys() == sources.keys(), "Runtime inventory changed")

    def verify_live(expected):
        for path, sha in expected.items():
            require(digest(path) == sha, f"Installed file differs: {path}")
        for name, sha in candidate["map"].items():
            require(digest(override / name) == sha, f"Installed map differs: {name}")

    verify_live(live)
    now = datetime.now(timezone.utc)
    backup = ROOT / "backups/bridge-transition" / now.strftime("AR2100-%Y%m%dT%H%M%S%fZ")
    backup.mkdir()
    new_hashes = {path: sha for path, (_, sha) in sources.items()}
    with TemporaryDirectory(prefix=".ar2100-trap-v2-", dir=game) as temp:
        stage = Path(temp)
        for path, (source, sha) in sources.items():
            shutil.copy2(path, backup / path.name)
            require(digest(backup / path.name) == live[path], f"Backup differs: {path}")
            shutil.copy2(source, stage / path.name)
            require(digest(stage / path.name) == sha, f"Staged file differs: {path}")
        check_game_closed()
        verify_live(live)
        replaced = []
        try:
            for path in sources:
                os.replace(stage / path.name, path)
                replaced.append(path)
            verify_live(new_hashes)
        except BaseException:
            for path in reversed(replaced):
                shutil.copy2(backup / path.name, stage / path.name)
                os.replace(stage / path.name, path)
            verify_live(live)
            raise

    receipt = backup / "installation.json"
    receipt.write_text(json.dumps({
        "status": "installed-pending-gameplay-qa",
        "installed_at_utc": now.isoformat(),
        "game": str(game),
        "area": AREA,
        "object": candidate["object"],
        "production": RUN.relative_to(ROOT).as_posix(),
        "renderer": {"before": live[renderer], "after": new_hashes[renderer]},
        "script": {"path": str(script), "before": live[script], "after": new_hashes[script]},
        "media_directory": str(media),
        "assets": candidate["assets"],
        "map": candidate["map"],
    }, indent=2) + "\n", encoding="utf-8")
    print(receipt)


if __name__ == "__main__":
    main()
