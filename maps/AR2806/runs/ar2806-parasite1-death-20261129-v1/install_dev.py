"""Install P1 death on Steam dev with a renderer rollback copy."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from prepare_media import ROOT, RUN, digest

sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path

DLL = "InfinityEngine-Enhancer.dll"


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    if re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M):
        raise RuntimeError("BG2EE ou InfinityLoader est encore ouvert.")


def verify(directory, expected):
    for name, sha in expected.items():
        if digest(directory / name) != sha:
            raise ValueError(f"Unexpected bytes: {directory / name}")


def install(run, reports, renderer, extra_preserved):
    check_game_closed()
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    area = (game / "iee-assets/bridge-transition/AR2806").resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    live = game / DLL
    if not all(path.is_relative_to(game) for path in (area, override, live.resolve(strict=True))):
        raise ValueError("Steam dev paths redirect outside the game")
    source = run / "runtime"
    media = {}
    map_hashes = next(iter(reports.values()))["map"]
    for name, report in reports.items():
        target = (area / name).resolve(strict=True)
        if target != area / name or report["map"] != map_hashes or set(report["assets"]) != {"death.bc1", "death.pcm"}:
            raise ValueError(f"Unexpected source or install directory: {name}")
        media.update({f"{name}/{file}": sha for file, sha in report["assets"].items()})
    if any((area / name).exists() for name in media):
        raise ValueError("Death media already installed")
    idle = json.loads((RUN.with_name("ar2806-parasites-idle-validated-20261129-v1") / "media.json").read_bytes())
    preserved = {f"{name}/{file}": sha for name, info in idle["parasites"].items()
                 for file, sha in info["assets"].items()}
    preserved.update(extra_preserved)
    preserved.update({path.name: digest(path) for path in area.iterdir() if path.is_file()})
    verify(area, preserved)
    verify(override, map_hashes)
    verify(source, media)

    before, after = digest(live), digest(renderer)
    now = datetime.now(timezone.utc)
    label = "-".join(reports)
    backup = ROOT / "backups/bridge-transition" / now.strftime(f"AR2806-{label}-death-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    saved = backup / DLL
    shutil.copy2(live, saved)
    verify(backup, {DLL: before})
    receipt = backup / "installation.json"
    with TemporaryDirectory(prefix=".ar2806-death-", dir=game) as directory:
        stage = Path(directory)
        shutil.copy2(renderer, stage / DLL)
        for name in media:
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / name, stage / name)
        verify(stage, {DLL: after, **media})
        check_game_closed()
        verify(game, {DLL: before})
        published = []
        renderer_changed = False
        try:
            for name in media:
                (stage / name).rename(area / name)
                published.append(name)
            os.replace(stage / DLL, live)
            renderer_changed = True
            verify(game, {DLL: after})
            verify(area, media)
            verify(area, preserved)
            verify(override, map_hashes)
            receipt.write_text(json.dumps({
                "status": "installed-pending-gameplay-qa", "installed_at_utc": now.isoformat(),
                "game": str(game), "production": run.relative_to(ROOT).as_posix(),
                "dll": {"before": before, "after": after}, "preserved": preserved,
                "map": map_hashes, "parasites": reports,
            }, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            if renderer_changed:
                shutil.copy2(saved, stage / DLL)
                os.replace(stage / DLL, live)
            for name in published:
                (area / name).rename(stage / name)
            raise
    print(receipt)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", type=Path)
    args = parser.parse_args()
    report = json.loads((RUN / "media.json").read_bytes())
    install(RUN, {"CREAT1": report}, args.renderer, {})


if __name__ == "__main__":
    main()
