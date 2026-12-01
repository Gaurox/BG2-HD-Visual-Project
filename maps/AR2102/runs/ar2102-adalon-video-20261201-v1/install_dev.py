"""Install or roll back the Adalon cutscene on the Steam development copy."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from prepare_media import MEDIA, ROOT, RUN, SCRIPT, digest, get_path


DLL = "InfinityEngine-Enhancer.dll"
BACKUPS = ROOT / "backups/bridge-transition"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def optional_hash(path):
    return digest(path) if path.is_file() else None


def check_game_closed():
    processes = subprocess.check_output(["tasklist", "/FO", "CSV", "/NH"])
    require(not re.search(rb'^"(?:Baldur(?:Real)?|InfinityLoader)\.exe"', processes, re.I | re.M),
            "Fermer BG2EE et InfinityLoader.")


def checked_copy(source, target, expected):
    shutil.copy2(source, target)
    require(digest(target) == expected, f"SHA-256 inattendu pour {target}")


def installation_paths():
    game = get_path("bg2ee_game_root", required=True).resolve(strict=True)
    override = (game / "override").resolve(strict=True)
    media_root = (game / "iee-assets/bridge-transition").resolve(strict=True)
    require(all(p.is_relative_to(game) for p in (override, media_root)), "Dossier redirigé hors de Steam dev")
    return game, override / SCRIPT, media_root / "AR2102"


def install(renderer_candidate):
    check_game_closed()
    game, script, media = installation_paths()
    ini = (game / "InfinityEngine-Enhancer.ini").read_text(encoding="utf-8-sig")
    require(re.search(r"^EnableBridgeTransitionPreview\s*=\s*true\s*$", ini, re.I | re.M),
            "EnableBridgeTransitionPreview est désactivé")
    report = json.loads((RUN / "media.json").read_bytes())
    require(set(report["assets"]) == set(MEDIA), "Inventaire Adalon incomplet")
    require(not media.exists(), f"Médias déjà présents dans {media}")
    renderer = game / DLL
    before = digest(renderer)
    after = digest(renderer_candidate)
    script_before = report["script"]["override_before"]
    script_after = report["script"]["sha256"]
    require(optional_hash(script) == script_before, "CUT44C a changé depuis la préparation")

    now = datetime.now(timezone.utc)
    backup = BACKUPS / now.strftime("AR2102-%Y%m%dT%H%M%S%fZ")
    backup.mkdir(parents=True)
    checked_copy(renderer, backup / DLL, before)
    if script_before:
        checked_copy(script, backup / SCRIPT, script_before)
    receipt = backup / "installation.json"
    result = {
        "status": "installed-pending-gameplay-qa", "installed_at_utc": now.isoformat(),
        "game": str(game), "production": RUN.relative_to(ROOT).as_posix(),
        "renderer": {"before": before, "after": after},
        "script": {"before": script_before, "after": script_after}, "assets": report["assets"],
    }

    with tempfile.TemporaryDirectory(prefix=".adalon-install-", dir=game) as tmp:
        stage = Path(tmp)
        (stage / "AR2102").mkdir()
        for name, sha256 in report["assets"].items():
            checked_copy(RUN / "AR2102" / name, stage / "AR2102" / name, sha256)
        checked_copy(renderer_candidate, stage / DLL, after)
        checked_copy(RUN / SCRIPT, stage / SCRIPT, script_after)
        check_game_closed()
        require(digest(renderer) == before and optional_hash(script) == script_before,
                "Installation modifiée pendant la copie")
        media_installed = renderer_installed = script_installed = False
        try:
            (stage / "AR2102").rename(media)
            media_installed = True
            os.replace(stage / DLL, renderer)
            renderer_installed = True
            os.replace(stage / SCRIPT, script)
            script_installed = True
            require(digest(renderer) == after and digest(script) == script_after, "Installation non conforme")
            require(all(digest(media / name) == sha for name, sha in report["assets"].items()),
                    "Médias installés non conformes")
            receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        except BaseException:
            if script_installed:
                if script_before:
                    checked_copy(backup / SCRIPT, stage / SCRIPT, script_before)
                    os.replace(stage / SCRIPT, script)
                else:
                    script.unlink()
            if renderer_installed:
                checked_copy(backup / DLL, stage / DLL, before)
                os.replace(stage / DLL, renderer)
            if media_installed:
                media.rename(stage / "AR2102")
            raise
    print(receipt)
    print(after)


def restore(receipt):
    check_game_closed()
    game, script, media = installation_paths()
    result = json.loads(receipt.read_bytes())
    require(result["game"] == str(game) and result["production"] == RUN.relative_to(ROOT).as_posix(),
            "Reçu incompatible avec cette installation")
    require(optional_hash(script) == result["script"]["after"], "CUT44C a déjà été rétabli ou modifié")
    require(media.is_dir() and set(p.name for p in media.iterdir()) == set(MEDIA) and
            all(digest(media / name) == sha for name, sha in result["assets"].items()),
            "Les médias Adalon ont été modifiés")
    previous = result["script"]["before"]
    with tempfile.TemporaryDirectory(prefix=".adalon-restore-", dir=game) as tmp:
        stage = Path(tmp)
        if previous:
            checked_copy(receipt.parent / SCRIPT, stage / "previous.bcs", previous)
        check_game_closed()
        require(optional_hash(script) == result["script"]["after"], "CUT44C a changé pendant la copie")
        media_moved = script_moved = False
        try:
            media.rename(stage / "AR2102")
            media_moved = True
            os.replace(script, stage / SCRIPT)
            script_moved = True
            if previous:
                os.replace(stage / "previous.bcs", script)
            require(optional_hash(script) == previous, "Restauration de CUT44C incomplète")
        except BaseException:
            if script_moved:
                os.replace(stage / SCRIPT, script)
            if media_moved:
                (stage / "AR2102").rename(media)
            raise
    print("CUT44C et ses effets natifs rétablis. Le renderer commun aux VINE reste installé.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("install").add_argument("renderer", type=Path)
    modes.add_parser("restore").add_argument("receipt", type=Path)
    args = parser.parse_args()
    if args.mode == "install":
        install(args.renderer.resolve(strict=True))
    else:
        restore(args.receipt.resolve(strict=True))


if __name__ == "__main__":
    main()
