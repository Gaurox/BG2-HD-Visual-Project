"""Project the lot onto the r4 ZIP, then run the packaged installer on small game folders with the real EEex.

Needs the r4 ZIP, a local BG2EE copy (`--game`), and the official EEex-v1.2.0.exe (`--eeex`). WeiDU BG2 HD is stubbed.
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
from zipfile import ZipFile

RELEASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RELEASE / 'tools'))
import project_eeex_auto_install as lot  # noqa: E402

SHELL = str(Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe')
MOD = ('BACKUP ~{0}/backup~\nAUTHOR ~test~\nBEGIN ~{0}~\nCOPY_EXISTING ~sw1h01.itm~ ~override/{0}.itm~\n')


def package(target, built):
    """Without a built archive, the lot is projected onto r4."""
    receipt = json.loads((RELEASE / 'manifests/local-archive-1.0.0-r4-area-animations-x2-splash.json').read_bytes())
    metadata = {}
    with ZipFile(built or RELEASE.parents[1] / receipt['archive']['path']) as parent:
        if not built:
            lot.project(parent, metadata)
        for info in parent.infolist():
            name = info.filename
            if (name.startswith(('bg2hd/tools/', 'bg2hd/manifests/', 'bg2hd/tra/'))
                    or name in ('bg2hd/renderer/override/M_IEEE.lua', 'bg2hd/bg2hd.tp2') or '/' not in name) and info.file_size < 3e7:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(metadata.get(name) or parent.read(name))


class Folder:
    def __init__(self, base, name, files, source, language):
        self.root = base / name
        self.root.mkdir(parents=True)
        for entry in files.iterdir():
            (shutil.copytree if entry.is_dir() else shutil.copy2)(entry, self.root / entry.name)
        for name in ('chitin.key', 'engine.lua'):
            shutil.copy2(source / name, self.root)
        real = source / 'BaldurReal.exe'
        shutil.copy2(real if real.exists() else source / 'Baldur.exe', self.root / 'Baldur.exe')
        (self.root / 'override').mkdir(exist_ok=True)
        for sub in {'data', 'lang/en_US/data', f'lang/{language}/data'}:
            if (source / sub).is_dir():
                (self.root / sub).mkdir(parents=True, exist_ok=True)
                for entry in (source / sub).iterdir():
                    if entry.is_file():
                        os.link(entry, self.root / sub / entry.name)
        for code in {'en_US', language}:
            (self.root / 'lang' / code).mkdir(parents=True, exist_ok=True)
            for entry in (source / 'lang' / code).glob('*.tlk'):
                shutil.copy2(entry, self.root / 'lang' / code)
        self.language = language

    def run(self, *arguments, stdin=''):
        script = self.root / 'bg2hd/tools/Invoke-BG2HDGui.ps1'
        done = subprocess.run([SHELL, '-NoProfile', '-NonInteractive', '-OutputFormat', 'Text', '-ExecutionPolicy', 'Bypass',
                               '-File', str(script), '-GameRoot', str(self.root), '-GuiPackageRoot', str(self.root / 'bg2hd'), *arguments],
                              input=stdin.encode(), capture_output=True, timeout=120)
        return done.returncode, done.stdout.decode('utf-8', 'replace'), done.stderr.decode('utf-8', 'replace')

    def inspect(self):
        code, out, err = self.run('-Action', 'Inspect')
        assert code == 0, err
        return json.loads(out)

    def install(self, archive, locale='ko_KR'):
        request = json.dumps(dict(mode='custom', components=[0], sprite_interpolation=False, game_language=self.language))
        return self.run('-Action', 'Install', '-UiLanguage', locale, '-GuiRequestPath', 'stdin',
                        *(['-EEexInstallerPath', str(archive)] if archive else ['-DownloadEEex']), stdin=request)

    def weidu(self, name):
        (self.root / f'{name}.tp2').write_text(MOD.format(name))
        subprocess.run([str(self.root / 'setup-bg2hd.exe'), f'{name}.tp2', '--noautoupdate', '--no-exit-pause', '--use-lang',
                        self.language, '--force-install-list', '0'], cwd=self.root, stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=120, check=True)

    def origin(self):
        return json.loads((self.root / 'bg2hd/state/dependency-bootstrap.json').read_text())['eeex_origin']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--eeex', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True, help='New folder on the same drive as the game')
    parser.add_argument('--zip', type=Path, help='Test this built archive as delivered')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    translations()
    args.work.mkdir(parents=True)
    files = args.work / 'package'
    files.mkdir()
    package(files, args.zip)
    archives = args.work / '다운로드 폴더'
    archives.mkdir()
    archive = archives / 'EEex-v1.2.0 (1).exe'
    shutil.copy2(args.eeex, archive)

    def ready(folder, result):
        # The stubbed package has no payload: BG2 HD itself stops later, after `eeex-ready`.
        assert '@@BG2HD|eeex-ready|' in result[1], result
        state = folder.inspect()
        assert state['eeex_state'] == 'compatible', state
        log = (folder.root / 'WeiDU.log').read_text('utf-8')
        assert log.upper().count('EEEX.TP2~ #0 #') == 2, log

    make = lambda name, language: Folder(args.work, name, files, args.game, language)  # noqa: E731

    def installed(name, language):
        folder = make(name, language)
        assert folder.inspect()['eeex_state'] == 'absent'
        ready(folder, folder.install(archive))
        assert folder.origin() == 'bg2hd-bootstrap'
        return folder

    def lost_files():
        """Files removed after installation (antivirus), first with nothing after EEex, then with a later mod."""
        folder = installed('jeu & co (fr)', 'fr_FR')
        lost = {'InfinityLoader.exe', 'LuaProvider.dll', 'InfinityLoader.ini'}
        for name in lost:
            (folder.root / name).unlink()
        state = folder.inspect()
        assert (state['eeex_state'], state['eeex_repairable']) == ('partial', True), state
        assert set(state['eeex_missing']) == lost, state
        ready(folder, folder.install(archive))
        folder.weidu('later')
        (folder.root / 'LuaProvider.dll').unlink()
        before = (folder.root / 'WeiDU.log').read_bytes()
        state = folder.inspect()
        assert (state['eeex_state'], state['eeex_repairable'], state['eeex_missing']) == ('partial', False, ['LuaProvider.dll']), state
        code, out, err = folder.install(archive)
        assert code and 'LuaProvider.dll' in err and 'EEex 이후' in err and 'eeex-install' not in out, (out, err)
        assert before == (folder.root / 'WeiDU.log').read_bytes()

    def lost_component():
        """One EEex component only, after a mod logged by WeiDU 251, with a damaged source file; then another version."""
        folder = make('composant', 'ko_KR')
        folder.weidu('earlier')
        ready(folder, folder.install(archive))
        subprocess.run([str(folder.root / 'setup-EEex.exe'), '--noautoupdate', '--no-exit-pause', '--language', '0',
                        '--force-uninstall-list', '1'], cwd=folder.root, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        (folder.root / 'EEex/EEex.ini').write_text('damaged')
        state = folder.inspect()
        assert (state['eeex_state'], state['eeex_repairable']) == ('partial', True) and 'WeiDU.log: EEex' in state['eeex_missing'], state
        ready(folder, folder.install(archive))
        assert (folder.root / 'EEex/EEex.ini').read_text() != 'damaged'
        assert 'EARLIER.TP2' in (folder.root / 'WeiDU.log').read_text('utf-8').upper()
        (folder.root / 'EEex.dll').write_bytes(b'other')
        (folder.root / 'LuaProvider.dll').unlink()
        state = folder.inspect()
        assert (state['eeex_state'], state['eeex_changed']) == ('unknown_or_changed', ['EEex.dll']), state
        code, out, err = folder.install(archive)
        assert code and 'EEex.dll' in err and 'eeex-install' not in out, (out, err)

    def failures():
        """Wrong local file, no connection, then EEex stopped by its own WeiDU."""
        folder = make('erreurs', 'ko_KR')
        wrong = archives / 'faux.exe'
        wrong.write_bytes(b'x' * 7862936)
        code, out, err = folder.install(wrong)
        assert code and '공식 EEex 1.2.0' in err and not (folder.root / 'EEex').exists(), (out, err)
        contract = folder.root / 'bg2hd/manifests/dependency-bootstrap.json'
        contract.write_text(re.sub(r'"asset_url": "[^"]+"', '"asset_url": "http://127.0.0.1:9/x.exe"',
                                   contract.read_text('utf-8')), 'utf-8')
        code, out, err = folder.install(None)
        assert code and '다운로드하지 못했습니다' in err and not (folder.root / 'EEex').exists(), (out, err)
        (folder.root / 'chitin.key').write_bytes(b'KEY V1  broken')
        code, out, err = folder.install(archive)
        assert code and 'SETUP-EEEX.DEBUG' in err and '(0, inactive)' in err, (out, err)
        assert (folder.root / 'SETUP-EEEX.DEBUG').exists()

    cases = [lambda: installed("Baldur's Gate II Enhanced Edition", 'en_US'), lambda: installed('발더스 게이트 II', 'ko_KR'),
             lost_files, lost_component, failures]
    with ThreadPoolExecutor(3) as pool:
        for future in [pool.submit(case) for case in cases]:
            future.result()
    print('EEEX_AUTO_INSTALL=PASSED')


def translations():
    rows = [line.split('|') for line in (lot.ROOT / json.loads(lot.CANDIDATE.read_bytes())['source']
            / 'package/bg2hd/tools/bg2hd-locales.txt').read_text('utf-8').splitlines() if line]
    assert len({row[0] for row in rows}) == len(rows) and {len(row) for row in rows} == {13}
    for row in rows:
        assert all(cell.strip() for cell in row), row[0]
        assert len({tuple(sorted(re.findall(r'{\d}', cell))) for cell in row[1:]}) == 1, row[0]


if __name__ == '__main__':
    main()
