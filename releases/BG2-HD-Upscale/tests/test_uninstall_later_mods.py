"""Removal of BG2 HD: a full removal stopped halfway can be finished or reinstalled over, on a small copy of the game.

The dialogues of a mod installed later need a real game: replayed on a copy, see docs/PILOTE_MODS_R3.md.
"""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile

from test_gpu_preference import RELEASE, ROOT, STEAM, check, extract, fake_game, preference
import bg2lib
import project_uninstall_later_mods as lot
from build_volume_candidate import MOD, checksums, sha_bytes

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r7-area-animations-x2-splash.json'
INSTALLER = 'bg2hd/tools/Install-BG2HD.ps1'
EEEX = ['InfinityLoader.exe', 'InfinityLoader.ini', 'EEex.dll']


def main():
    source = ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']
    with ZipFile(source) as parent, tempfile.TemporaryDirectory(prefix='bg2hd-removal-') as temporary:
        temp, metadata = Path(temporary).resolve(), {}
        lot.project(parent, metadata)
        names = checksums(parent)
        check(set(metadata) <= set(names) and len(metadata) == 7, f'members: {sorted(metadata)}')
        for member in (STEAM, INSTALLER):
            check(metadata[member].isascii() and b"'--uninstall'" not in metadata[member], f'{member}: --uninstall')
        extract(parent, metadata, temp / 'package')
        official = json.loads(parent.read(MOD + 'runtime-compatibility.json'))['target_game']['sha256']
        (temp / 'desktop').mkdir()

        def run(game, script, *arguments, fails=False):
            done = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                                   '-File', str(temp / 'package' / script), '-GameRoot', str(game), *arguments],
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            text = done.stdout.decode(errors='replace')
            check(bool(done.returncode) == fails, f'{game.name}, {arguments}: ' + text)
            return text

        steam = lambda game, action, **options: run(  # noqa: E731
            game, STEAM, '-Action', action, '-DesktopPath', str(temp / 'desktop'), '-SkipProcessCheck', **options)
        state = lambda game: json.loads((game / 'bg2hd/state/steam-launcher.json').read_text('utf-8-sig'))  # noqa: E731

        def restored(game):
            check(sha_bytes((game / 'Baldur.exe').read_bytes()) == official and not (game / 'BaldurReal.exe').exists(), 'Baldur.exe')
            check(state(game)['phase'] == 'vanilla-restored', state(game)['phase'])

        def stopped(name, repaired=False):
            """What r7 leaves: EEex gone, Baldur.exe still the loader; Steam can then put Baldur.exe back."""
            game = fake_game(temp / f"{name} d'été", official)
            steam(game, 'Install')
            steam(game, 'Uninstall')
            (game / 'aside').mkdir()
            for file in EEEX:
                shutil.move(game / file, game / 'aside' / file)
            (game / 'WeiDU.log').write_text('// Recently Uninstalled: ~EEEX/EEEX.TP2~ #0 #0\n', encoding='ascii')
            path = game / 'bg2hd/state/steam-launcher.json'
            path.write_text(json.dumps(dict(state(game), phase='vanilla-removal-incomplete')), 'utf-8')
            if repaired:
                shutil.copyfile(game / 'BaldurReal.exe', game / 'Baldur.exe')
            return game

        def finish(name, repaired):
            game = stopped(name, repaired)
            text = run(game, INSTALLER, '-GuiPackageRoot', str(temp / 'package/bg2hd'), '-Action', 'InspectUninstall')
            check('"uninstall_phase":  "vanilla-removal-incomplete"' in text, text)
            run(game, INSTALLER, '-GuiPackageRoot', str(temp / 'package/bg2hd'), '-Action', 'Uninstall', '-NonInteractive',
                '-GuiUninstallMode', 'keep-eeex' if repaired else 'full-vanilla')
            restored(game)

        def reinstall(name, repaired):
            game = stopped(name, repaired)
            for file in EEEX:
                shutil.move(game / 'aside' / file, game / file)
            (game / 'WeiDU.log').write_text('~EEEX/EEEX.TP2~ #0 #0\n~EEEX/EEEX.TP2~ #0 #1\n', encoding='ascii')
            steam(game, 'Install')
            check(state(game)['phase'] == 'installed', state(game)['phase'])
            check(sha_bytes((game / 'BaldurReal.exe').read_bytes()) == official, 'BaldurReal.exe')
            check(sha_bytes((game / 'Baldur.exe').read_bytes()) != official, 'Baldur.exe not replaced')
            steam(game, 'Uninstall')
            check(state(game)['phase'] == 'eeex-retained', state(game)['phase'])
            preference(game / 'BaldurReal.exe', None)

        def unknown(name, _):
            """An unknown BaldurReal.exe is never deleted."""
            game = stopped(name, True)
            (game / 'BaldurReal.exe').write_bytes(b'other')
            steam(game, 'RestoreVanilla', fails=True)
            check((game / 'BaldurReal.exe').read_bytes() == b'other', 'BaldurReal.exe lost')

        def refused(name, _):
            """Without a stopped removal, BG2 HD must be removed first."""
            game = fake_game(temp / name, official)
            steam(game, 'Install')
            steam(game, 'RestoreVanilla', fails=True)
            check(state(game)['phase'] == 'installed', state(game)['phase'])
            steam(game, 'Uninstall')

        def core_lost(name, _):
            """BG2 HD still launches the game, but its Core is no longer in WeiDU.log."""
            game = fake_game(temp / name, official)
            detection = json.loads((temp / 'package/bg2hd/manifests/dependency-bootstrap.json').read_bytes())['eeex']['detection']
            for file in detection['required_paths'] + [row['path'] for row in detection['exact_files']]:
                origin, target = Path(bg2lib.GAME_DIR) / file, game / file
                target.parent.mkdir(parents=True, exist_ok=True)
                if origin.is_dir():
                    shutil.copytree(origin, target, dirs_exist_ok=True)
                elif not target.exists():
                    shutil.copyfile(origin, target)
            steam(game, 'Install')
            script = game / 'EEex_scripts/EEex_UncapFPS_Patch.lua'
            ours, original = script.read_bytes(), (game / 'EEex/copy' / script.relative_to(game)).read_bytes()
            check(ours != original, 'script not replaced')
            script.write_bytes(original)  # EEex reinstalled by WeiDU
            steam(game, 'Install')
            check(script.read_bytes() == ours, 'script not replaced again')
            script.write_bytes(b'other')
            steam(game, 'Uninstall', fails=True)
            script.write_bytes(original)
            run(game, INSTALLER, '-GuiPackageRoot', str(temp / 'package/bg2hd'), '-Action', 'Uninstall', '-NonInteractive',
                '-GuiUninstallMode', 'keep-eeex')
            check(state(game)['phase'] == 'eeex-retained' and script.read_bytes() == original, state(game)['phase'])

        cases = [(finish, 'finish', False), (finish, 'finish-steam', True), (reinstall, 'reinstall', False),
                 (reinstall, 'reinstall-steam', True), (unknown, 'unknown', None), (refused, 'refused', None),
                 (core_lost, 'core-lost', None)]

        def play(case):
            function, name, repaired = case
            function(name, repaired)
            print(f'{name} PASSED', flush=True)

        with ThreadPoolExecutor(3) as pool:
            list(pool.map(play, cases))


if __name__ == '__main__':
    main()
