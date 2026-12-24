"""Another EEex version is installed: clear refusal, nothing written, and the advice given leads to a working EEex 1.2.0.

The other version is simulated: real EEex 1.2.0 with changed binaries and one extra script. WeiDU BG2 HD is stubbed.
Needs the r8 ZIP, a local BG2EE copy (`--game`) and the official EEex-v1.2.0.exe (`--eeex`).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from test_eeex_auto_install import RELEASE, Folder
import project_eeex_version_message as lot
from build_volume_candidate import ROOT

KEYS = 'eeexMismatch', 'eeexMismatchMods', 'eeexMismatchNext'


def texts():
    """Same columns and placeholders in every row, and the three messages by language."""
    source = ROOT / json.loads(lot.CANDIDATE.read_bytes())['source']
    rows = [line.split('|') for line in (source / 'package/bg2hd/tools/bg2hd-locales.txt').read_text('utf-8').splitlines() if line]
    assert len({row[0] for row in rows}) == len(rows) and {len(row) for row in rows} == {13}
    for row in rows:
        assert all(cell.strip() for cell in row), row[0]
        assert len({tuple(sorted(re.findall(r'{\d}', cell))) for cell in row[1:]}) == 1, row[0]
    table = {row[0]: row[1:] for row in rows}
    return {code: [table[key][i].replace('{0}', '1.2.0') for key in KEYS] for i, code in enumerate(table['locale'])}


def package(target):
    receipt = json.loads((RELEASE / 'manifests/local-archive-1.0.0-r8-area-animations-x2-splash.json').read_bytes())
    metadata = {}
    with ZipFile(ROOT / receipt['archive']['path']) as parent:
        lot.project(parent, metadata)
        assert len(metadata) == 6, sorted(metadata)
        for info in parent.infolist():
            name = info.filename
            if (name.startswith(('bg2hd/tools/', 'bg2hd/manifests/', 'bg2hd/tra/', 'bg2hd/startup/'))
                    or name in ('bg2hd/renderer/override/M_IEEE.lua', 'bg2hd/bg2hd.tp2') or '/' not in name) and info.file_size < 3e7:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(metadata.get(name) or parent.read(name))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', type=Path, required=True)
    parser.add_argument('--eeex', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True, help='New folder on the same drive as the game')
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    messages = texts()
    files = args.work / 'package'
    files.mkdir(parents=True)
    package(files)

    def case(name, language, later, locales):
        folder = Folder(args.work, name, files, args.game, language)
        assert '@@BG2HD|eeex-ready|' in folder.install(args.eeex)[1]
        if later:
            folder.weidu('later')
        for file in ('EEex.dll', 'InfinityLoader.exe', 'LuaProvider.dll'):
            (folder.root / file).write_bytes((folder.root / file).read_bytes() + b'other version')
        (folder.root / 'EEex/copy/EEex_scripts/B3AttackInfo.lua').write_text('-- 1.3 module')
        state = folder.inspect()
        assert (state['eeex_state'], state['eeex_repairable'], state['eeex_others_after']) == ('unknown_or_changed', False, later), state
        snapshot = lambda: {path: path.stat().st_mtime_ns for path in folder.root.rglob('*')  # noqa: E731
                            if path.is_file() and 'state' not in path.parts}
        before = snapshot()
        for locale in locales:
            code, out, err = folder.install(args.eeex, locale)
            mismatch, mods, following = messages[locale]
            flat = re.sub(r'\s+', '', err)
            has = lambda text: re.sub(r'\s+', '', text) in flat  # noqa: E731
            assert code and has(mismatch) and has(following) and has('EEex.dll') and has(mods) == later, (locale, err)
            assert 'eeex-install' not in out, out
        assert snapshot() == before, 'The refusal changed the game folder'

        # Follow the advice: remove EEex with its own installer, then let BG2 HD install the right version.
        subprocess.run([str(folder.root / 'setup-EEex.exe'), '--noautoupdate', '--no-exit-pause', '--language', '0',
                        '--force-uninstall-list', '1', '0'], cwd=folder.root, stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        state = folder.inspect()
        assert state['eeex_state'] == 'inactive', state
        assert '@@BG2HD|eeex-ready|' in folder.install(args.eeex)[1]
        assert folder.inspect()['eeex_state'] == 'compatible'
        active = [line for line in (folder.root / 'WeiDU.log').read_text('utf-8').upper().splitlines() if line.startswith('~')]
        assert sum('EEEX.TP2~ #0 #' in line for line in active) == 2 and any('LATER.TP2' in line for line in active) == later, active

    codes = list(messages)
    cases = [('seul (fr)', 'fr_FR', False, codes[:6]), ('mod apres', 'en_US', True, codes[6:])]
    with ThreadPoolExecutor(2) as pool:
        for future in [pool.submit(case, *arguments) for arguments in cases]:
            future.result()
    print('EEEX_VERSION_MESSAGE=PASSED')


if __name__ == '__main__':
    main()
