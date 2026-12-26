"""EEex 1.2.0 and 1.3.1 are both accepted, never mixed: Core installed, updated and removed by WeiDU on small game copies.

Without `--eeex-131`, 1.3.1 is simulated: real EEex 1.2.0 whose eight binaries are changed, and the packaged pins with them.
Needs the r8 ZIP, a local BG2EE copy on the drive of `--work` and the official EEex-v1.2.0.exe (`--eeex`).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import winreg
from zipfile import ZipFile

from test_eeex_auto_install import RELEASE, SHELL, Folder
from test_gpu_preference import preference
import bg2lib
import project_eeex_131 as lot
from build_volume_candidate import ROOT, checksums, json_bytes, sha_bytes

MARK = b'simulated 1.3.1'
PACKAGED = tuple(f'bg2hd/{name}/' for name in ('tools', 'manifests', 'tra', 'startup', 'renderer', 'options'))


def package(target, eeex=None, archive=None):
    """Extract r8 with the lot, or a built `archive` as delivered; `eeex` holds the simulated 1.3.1 binaries, when the real installer is not given."""
    receipt = json.loads((RELEASE / 'manifests/local-archive-1.0.0-r8-area-animations-x2-splash.json').read_bytes())
    metadata = {}
    with ZipFile(archive or ROOT / receipt['archive']['path']) as parent:
        if archive:
            metadata = {name: parent.read(name) for name in (lot.CONTRACT, lot.RUNTIME)}
        else:
            lot.project(parent, metadata)
        assert set(metadata) <= set(checksums(parent)) and (archive or len(metadata) == 16), sorted(metadata)
        for name, old in ({} if archive else {member: parent.read(member) for member in metadata}).items():
            digest = sha_bytes(old).encode()
            assert not any(digest in data for data in metadata.values()), f'Stale pin of {name}'
        if eeex:
            contract, runtime = json.loads(metadata[lot.CONTRACT]), json.loads(metadata[lot.RUNTIME])
            for row in contract['eeex']['also_accepted'][0]['exact_files'] + runtime['eeex']['also_accepted'][0]['files']:
                row.update(sha256=sha_bytes(eeex[row['path']]), bytes=len(eeex[row['path']]))
            metadata.update({lot.CONTRACT: json_bytes(contract), lot.RUNTIME: json_bytes(runtime)})
        for info in parent.infolist():
            name = info.filename
            if (name.startswith(PACKAGED) or name == 'bg2hd/bg2hd.tp2' or '/' not in name) and info.file_size < 3e7:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(metadata.get(name) or parent.read(name))
    return json.loads(metadata[lot.CONTRACT])['eeex'], json.loads(metadata[lot.RUNTIME])['target_game']['sha256']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--eeex', type=Path, required=True)
    parser.add_argument('--eeex-131', type=Path, help='Official EEex-v1.3.1.exe: test the real version')
    parser.add_argument('--work', type=Path, required=True, help='New folder on the same drive as the game')
    parser.add_argument('--zip', type=Path, help='Test this built archive as delivered')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    (args.work / 'desktop').mkdir(parents=True)
    os.environ['BG2HD_DESKTOP_PATH'] = str((args.work / 'desktop').resolve())
    installers = {'1.2.0': args.eeex.resolve(), '1.3.1': args.eeex_131 and args.eeex_131.resolve()}

    def extract(root, version):
        # The self-extractor returns before its WeiDU: Start-Process waits for both, as the packaged installer does.
        answers = '--noautoupdate --no-exit-pause --use-lang en_US --language 0 --force-install-list 0 1'
        subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-Command',
                        "$p = Start-Process -FilePath $env:T_EXE -ArgumentList $env:T_ARGS -Wait -PassThru; exit $p.ExitCode"],
                       env=dict(os.environ, T_EXE=str(installers[version]), T_ARGS=f'-s "-d{root}" "-sp{answers}"'),
                       cwd=args.work, stdin=subprocess.DEVNULL, timeout=300, check=True)

    simulated = None
    if not args.eeex_131:
        probe = args.work / 'probe'
        files = probe / 'package'
        files.mkdir(parents=True)
        eeex, _ = package(files)
        folder = Folder(probe, 'game', files, args.game, 'en_US')
        extract(folder.root, '1.2.0')
        simulated = {row['path']: (folder.root / row['path']).read_bytes() + MARK for row in eeex['detection']['exact_files']}
    files = args.work / 'package'
    files.mkdir()
    eeex, official = package(files, simulated, args.zip)
    executable = next(path for path in (Path(bg2lib.GAME_DIR) / name for name in ('Baldur.exe', 'BaldurReal.exe'))
                      if path.is_file() and sha_bytes(path.read_bytes()) == official)
    dll = sha_bytes((files / 'bg2hd/renderer/InfinityEngine-Enhancer.dll').read_bytes())
    pins = {'1.2.0': eeex['detection']['exact_files'], '1.3.1': eeex['also_accepted'][0]['exact_files']}
    digest = {version: {row['path']: row['sha256'] for row in rows} for version, rows in pins.items()}

    def put_eeex(folder, version):
        """Install or update EEex with its own installer: WeiDU removes and puts back the mods listed after it."""
        if version == '1.2.0' or installers['1.3.1']:
            extract(folder.root, version)
        else:
            if not (folder.root / 'setup-EEex.exe').exists():
                extract(folder.root, '1.2.0')
            old = {value: name for name, value in digest['1.2.0'].items()}
            changed = 0
            for path in (folder.root / 'EEex').rglob('*'):
                if path.is_file() and path.name in simulated and sha_bytes(path.read_bytes()) in old:
                    path.write_bytes(path.read_bytes() + MARK)
                    changed += 1
            assert changed >= 8, changed
            done = subprocess.run([str(folder.root / 'setup-EEex.exe'), '--noautoupdate', '--no-exit-pause', '--language', '0',
                                   '--force-install-list', '0', '1'], cwd=folder.root, stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=300)
            assert done.returncode in (0, 3), done.stdout.decode(errors='replace')[-2000:]
        for name, value in digest[version].items():
            assert sha_bytes((folder.root / name).read_bytes()) == value, (folder.root.name, version, name)

    name_of = lambda folder: sha_bytes((folder.root / 'Baldur.exe').read_bytes())  # noqa: E731
    phase = lambda folder: json.loads((folder.root / 'bg2hd/state/steam-launcher.json').read_text('utf-8-sig'))['phase']  # noqa: E731

    def expect(folder, version, state='compatible'):
        found = folder.inspect()
        assert (found['eeex_state'], found['eeex_required_version']) == (state, version), found
        return found

    def core(folder, archive=None):
        code, out, err = folder.install(archive, 'en_US')
        assert code == 0, (folder.root.name, out[-2500:], err[-2500:])
        assert phase(folder) == 'installed' and expect(folder, folder.version)['installed_components'] == 1
        assert sha_bytes((folder.root / 'BaldurReal.exe').read_bytes()) == official
        assert name_of(folder) not in (official, *(digest[version]['InfinityLoader.exe'] for version in digest))
        assert sha_bytes((folder.root / 'InfinityEngine-Enhancer.dll').read_bytes()) == dll, 'Unexpected renderer DLL'

    def remove(folder, mode):
        code, out, err = folder.run('-Action', 'Uninstall', '-GuiUninstallMode', mode)
        assert code == 0, (folder.root.name, out[-2500:], err[-2500:])
        log = (folder.root / 'WeiDU.log').read_text('utf-8').upper()
        assert not re.search(r'(?m)^~BG2HD', log), log
        if mode == 'keep-eeex':
            assert phase(folder) == 'eeex-retained'
            assert name_of(folder) == digest[folder.version]['InfinityLoader.exe'], 'Baldur.exe is not the current loader'
            expect(folder, folder.version)
        else:
            assert phase(folder) == 'vanilla-restored' and name_of(folder) == official
            assert not (folder.root / 'BaldurReal.exe').exists() and not re.search(r'(?m)^~EEEX', log), log
            assert not [name for name in digest['1.2.0'] if (folder.root / name).exists()]

    def refused(folder, archive, *texts):
        before = {path: path.stat().st_mtime_ns for path in folder.root.rglob('*') if path.is_file() and 'state' not in path.parts}
        code, out, err = folder.install(archive, 'en_US')
        flat = re.sub(r'\s+', '', err)
        assert code and all(re.sub(r'\s+', '', text) in flat for text in texts) and 'eeex-install' not in out, (out, err)
        assert before == {path: path.stat().st_mtime_ns for path in folder.root.rglob('*')
                          if path.is_file() and 'state' not in path.parts}, 'The refusal changed the game folder'

    def make(name):
        folder = Folder(args.work, name, files, args.game, 'en_US')
        folder.root = folder.root.resolve()
        shutil.copyfile(executable, folder.root / 'Baldur.exe')
        (folder.root / 'steam_appid.txt').write_text('257350', encoding='ascii')
        folder.version = '1.2.0'
        return folder

    def absent():
        """Nothing installed: BG2 HD still puts 1.2.0 itself."""
        folder = make('absent')
        expect(folder, '1.2.0', 'absent')
        core(folder, installers['1.2.0'])
        remove(folder, 'keep-eeex')
        core(folder)
        remove(folder, 'full-vanilla')

    def newer():
        """1.3.1 already there."""
        folder = make("newer d'été")
        put_eeex(folder, '1.3.1')
        folder.version = '1.3.1'
        core(folder)
        remove(folder, 'keep-eeex')
        core(folder)
        remove(folder, 'full-vanilla')

    def updated():
        """EEex updated under BG2 HD, then put back to 1.2.0 while Baldur.exe is still the 1.3.1 loader."""
        folder = make('updated')
        core(folder, installers['1.2.0'])
        put_eeex(folder, '1.3.1')
        folder.version = '1.3.1'
        assert phase(folder) == 'installed' and expect(folder, '1.3.1')['installed_components'] == 1
        remove(folder, 'keep-eeex')
        if installers['1.3.1'] is None:
            for path in (folder.root / 'EEex').rglob('*'):
                if path.is_file() and path.name in simulated and path.read_bytes().endswith(MARK):
                    path.write_bytes(path.read_bytes()[:-len(MARK)])
        put_eeex(folder, '1.2.0')
        folder.version = '1.2.0'
        assert name_of(folder) == digest['1.3.1']['InfinityLoader.exe']
        core(folder)
        remove(folder, 'full-vanilla')

    def mixed():
        """Mixed, incomplete and unknown versions."""
        folder = make('mixed')
        put_eeex(folder, '1.2.0')
        old = {name: (folder.root / name).read_bytes() for name in digest['1.2.0']}
        put_eeex(folder, '1.3.1')
        new = {name: (folder.root / name).read_bytes() for name in digest['1.2.0']}
        for name in ('EEex.dll', 'InfinityLoader.exe'):
            (folder.root / name).write_bytes(old[name])
            found = expect(folder, '1.2.0', 'unknown_or_changed')
            assert found['eeex_changed'] == [name] and found['eeex_accepted_versions'] == '1.2.0 / 1.3.1', found
            refused(folder, installers['1.2.0'], '1.2.0 / 1.3.1', name)
            (folder.root / name).write_bytes(new[name])
        (folder.root / 'LuaProvider.dll').unlink()
        assert expect(folder, '1.3.1', 'partial')['eeex_missing'] == ['LuaProvider.dll']
        refused(folder, installers['1.2.0'], 'official EEex 1.3.1 installer')
        for name in digest['1.2.0']:
            (folder.root / name).write_bytes(new[name] + b'other')
        assert len(expect(folder, '1.2.0', 'unknown_or_changed')['eeex_changed']) == 8

    try:
        with ThreadPoolExecutor(4) as pool:
            jobs = {function.__name__: pool.submit(function) for function in (absent, newer, updated, mixed)}
        failed = False
        for name, job in jobs.items():
            error = job.exception()
            failed |= bool(error)
            print(f'{name}: ' + (f'FAILED {type(error).__name__}: {error}' if error else 'PASSED'), flush=True)
    finally:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\DirectX\UserGpuPreferences'):
            for name in ('absent', "newer d'été", 'updated', 'mixed'):
                preference((args.work / name / 'BaldurReal.exe').resolve(), None)
    assert not list((args.work / 'desktop').iterdir()), 'Shortcut left'
    if failed:
        raise SystemExit(1)
    print('EEEX_131=PASSED', '(real 1.3.1)' if args.eeex_131 else '(simulated 1.3.1)')


if __name__ == '__main__':
    main()
