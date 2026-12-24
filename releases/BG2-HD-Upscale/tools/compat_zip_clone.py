"""Replay a player's path with a real release ZIP: stock game, mods, ZIP extracted, complete installer.

  unpack <package>  --zip ZIP           extract the release once, CRC checked
  create <mod>                          stock game from the snapshot, own window title and Documents profile
  (mods installed before BG2 HD: compat_clone.py install <mod> ...)
  release <mod> <package> --eeex EXE    files of the ZIP, then Install-BG2HD.ps1 as the GUI calls it
  repair <mod> --eeex EXE               the installer again, on an installed copy
  audit <mod>                           compat_clone audit against an installed game of the same release
  remove <mod> keep-eeex|full-vanilla   the uninstaller as the GUI calls it
  snapshot <mod> <name>                 sizes and SHA-1 of the files the game reads, to compare two states

steam_appid.txt is only present while the installer runs: with it, the copy would sync its saves to Steam Cloud.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import time
from zipfile import ZipFile

import compat_clone as clone

VANILLA = clone.ROOT.parent / "bg2ee-installations/2026-11-27_162618/vanilla.tar"


@contextmanager
def steam_id(game):
    app, off = game / "steam_appid.txt", game / "steam_appid.txt.retire"
    if off.exists():
        off.rename(app)
    try:
        yield
    finally:
        if app.exists():
            app.rename(off)


def unpack(args):
    if args.package.exists():
        raise SystemExit("Choose a new package folder")
    with ZipFile(args.zip) as archive:
        names = [i.filename for i in archive.infolist() if not i.is_dir()]
    root = args.package.resolve()
    for folder in {(root / name).parent for name in names}:  # ZipFile.extract cannot create one folder from two threads
        folder.mkdir(parents=True, exist_ok=True)

    def part(index):
        with ZipFile(args.zip) as archive:
            for name in names[index::6]:
                archive.extract(name, root)

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(part, range(6)))
    clone.say(f"{len(names)} files in {root}")


def create(args):
    home, game = clone.paths(args.mod)
    profile = clone.DOCUMENTS / clone.title(args.mod)
    if game.exists() or profile.exists():
        raise SystemExit("Clone or profile already exists")
    game.mkdir(parents=True)
    with tarfile.open(VANILLA) as archive:
        archive.extractall(game, filter="data")
    engine = game / "engine.lua"
    engine.write_text(re.sub(r'engine_name = ".*"', f'engine_name = "{clone.title(args.mod)}"',
                             engine.read_text(encoding="utf-8")), encoding="utf-8")
    source_title = re.search(r'engine_name = "(.*)"', (clone.WITNESS / "engine.lua").read_text(encoding="utf-8"))[1]
    profile.mkdir()
    shutil.copy2(clone.DOCUMENTS / source_title / "Baldur.lua", profile)
    shutil.copytree(clone.SEED, profile / "save" / clone.SEED_SLOT)
    shutil.copy2(clone.WITNESS / "setup-bg2hd.exe", game / "weidu-qa.exe")  # WeiDU 251 for the mods
    (home / "clone.json").write_text(json.dumps({"source": str(game), "linked": {}}), encoding="utf-8")
    clone.say(str(game))


def installer(game, home, label, arguments, request=""):
    command = ["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File",
               str(game / "bg2hd/tools/Invoke-BG2HDGui.ps1"), "-GameRoot", str(game), "-GuiPackageRoot", str(game / "bg2hd"), *arguments]
    started = time.monotonic()
    with steam_id(game):
        result = subprocess.run(command, cwd=game, input=request.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                env={**os.environ, "BG2HD_DESKTOP_PATH": str(home)})
    text = result.stdout.decode("utf-8", "replace")
    (home / f"{label}-{time.strftime('%Y%m%d-%H%M%S')}.out").write_text(text, encoding="utf-8")
    clone.say(f"{label}: exit={result.returncode} {time.monotonic() - started:.0f} s\n" + "\n".join(text.splitlines()[-6:]))
    if result.returncode:
        raise SystemExit(1)


def repair(args):
    home, game = clone.paths(args.mod)
    installer(game, home, "install-bg2hd", ["-Action", "Install", "-UiLanguage", "fr_FR", "-GuiRequestPath", "stdin",
              "-EEexInstallerPath", str(args.eeex.resolve())], json.dumps({"mode": "complete", "game_language": "fr_FR"}))
    clone.verify(args)


def release(args):
    home, game = clone.paths(args.mod)
    package, linked = args.package.resolve(), {}
    for source in package.rglob("*"):
        if not source.is_file():
            continue
        name = source.relative_to(package).as_posix()
        target = game / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name.startswith("bg2hd/payload/") and source.stat().st_size >= clone.LINK_MINIMUM:
            os.link(source, target)
            linked[name] = clone.stamp(source)
        else:
            shutil.copy2(source, target)
    (home / "clone.json").write_text(json.dumps({"source": str(package), "linked": linked}), encoding="utf-8")
    repair(args)


def audit(args):
    home, _ = clone.paths(args.mod)
    record = home / "clone.json"
    original = record.read_bytes()
    try:
        record.write_text(json.dumps({"source": str(args.reference.resolve()), "linked": {}}), encoding="utf-8")
        clone.audit(args)
    finally:
        record.write_bytes(original)


def remove(args):
    home, game = clone.paths(args.mod)
    installer(game, home, f"remove-{args.mode}", ["-Action", "Uninstall", "-UiLanguage", "fr_FR", "-GuiUninstallMode", args.mode])
    clone.verify(args)


def snapshot(args):
    home, game = clone.paths(args.mod)
    skipped = re.compile(r"bg2hd/|.*/backup/|.*\.(log|debug)$|sources/", re.I)
    files = [p for p in game.rglob("*") if p.is_file() and not skipped.match(p.relative_to(game).as_posix())]
    with ThreadPoolExecutor(8) as pool:
        digests = list(pool.map(lambda p: hashlib.sha1(p.read_bytes()).hexdigest(), files))
    record = {p.relative_to(game).as_posix().lower(): d for p, d in zip(files, digests)}
    (home / f"state-{args.name}.json").write_text(json.dumps(record), encoding="utf-8")
    clone.say(f"state-{args.name}: {len(record)} files")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(required=True)
    for function in (unpack, create, release, repair, audit, remove, snapshot):
        command = commands.add_parser(function.__name__)
        command.set_defaults(function=function)
        if function is not unpack:
            command.add_argument("mod")
        if function in (unpack, release):
            command.add_argument("package", type=Path)
        if function is unpack:
            command.add_argument("--zip", type=Path, required=True)
        if function in (release, repair):
            command.add_argument("--eeex", type=Path, required=True)
        if function is audit:
            command.add_argument("--reference", type=Path, default=clone.PILOT / "R7/game")
        if function is remove:
            command.add_argument("mode", choices=("keep-eeex", "full-vanilla"))
        if function is snapshot:
            command.add_argument("name")
    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
