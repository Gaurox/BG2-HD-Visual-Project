"""World map guard with the packaged WeiDU: HD image on the original map, a larger map of a mod or EET kept."""
import json
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT / 'pipeline/scripts')]
import bg2lib
import project_worldmap_mod as lot

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r6-area-animations-x2-splash.json'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def wmp(*maps):
    entries = b''.join(struct.pack('<8s2I', image, *size).ljust(0xb8, b'\0') for image, size in maps)
    return b'WMAPV1.0' + struct.pack('<2I', len(maps), 0x10) + entries


def main():
    original, large = (b'WORLDMAP', (1470, 700)), (b'WORLDMAP', (4900, 3500))
    tob = (b'TOBMAP72', (675, 491))
    # name: files of override, is the HD image expected
    cases = {
        'stock': ({}, True),
        'zones-added': ({'worldmap.wmp': wmp(original), 'worldm25.wmp': wmp(tob)}, True),
        'lower-case': ({'worldmap.wmp': wmp((b'worldmap', (1470, 700)))}, True),
        'large-map': ({'worldmap.wmp': wmp(large), 'worldm25.wmp': wmp(large)}, False),
        'large-second': ({'worldmap.wmp': wmp(original, large)}, False),
        'large-tob-only': ({'worldmap.wmp': wmp(original), 'worldm25.wmp': wmp(large)}, False),
        'eet': ({'EET.flag': b'EET', 'worldmap.wmp': wmp(original)}, False),
    }
    with ZipFile(ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']) as parent, \
            tempfile.TemporaryDirectory(prefix='bg2hd-worldmap-') as folder:
        metadata = {}
        candidate = lot.project(parent, metadata)
        old, new = parent.read(lot.TP2).decode(), metadata[lot.TP2].decode()
        check(new.replace(lot.guard(candidate), lot.BEFORE) == old and set(metadata) == {lot.TP2}, 'TP2 changed elsewhere')
        runtime = json.loads(parent.read('bg2hd/manifests/runtime-compatibility.json'))
        check(all(candidate['image'] not in row['files'] for row in
                  runtime['renderer']['startup_loading']['refresh_components']), 'the image is pinned')
        source, = re.findall(r'COPY_LARGE ~([^~]+)~', lot.COPY)
        hd, exe = parent.read(source), parent.read('setup-bg2hd.exe')
        text = ('BACKUP ~fixture/backup~\nAUTHOR ~BG2HD test~\n'
                + ('AUTO_EVAL_STRINGS\n' if re.search(r'(?m)^AUTO_EVAL_STRINGS', new) else '')
                + 'BEGIN ~C120~\nDESIGNATED 120\n' + lot.guard(candidate))
        for name, (extra, wanted) in cases.items():
            game = pathlib.Path(folder) / name
            for path in ('override', 'lang/en_US', 'fixture', str(pathlib.PurePosixPath(source).parent)):
                (game / path).mkdir(parents=True)
            (game / 'setup-fixture.exe').write_bytes(exe)
            for path in ('chitin.key', 'lang/en_US/dialog.tlk'):
                shutil.copyfile(pathlib.Path(bg2lib.GAME_DIR) / path, game / path)
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(game / 'data'),
                            str(pathlib.Path(bg2lib.GAME_DIR) / 'data')], check=True, stdout=subprocess.DEVNULL)
            (game / 'weidu.conf').write_text('lang_dir = en_US\n', encoding='ascii')
            (game / 'fixture/fixture.tp2').write_text(text, encoding='ascii', newline='\n')
            (game / source).write_bytes(hd)
            for path, data in {'WORLDMAP.MOS': b'image of the mod', **extra}.items():
                (game / 'override' / path).write_bytes(data)
            image = game / 'override/WORLDMAP.MOS'
            command = [str(game / 'setup-fixture.exe'), '--noautoupdate', '--language', '0', '--no-exit-pause', '--skip-at-view']
            try:
                for step, option, expected in (('install', '--force-install-list', wanted),
                                               ('reinstall', '--force-install-list', wanted),
                                               ('uninstall', '--force-uninstall-list', False)):
                    result = subprocess.run([*command, option, '120'], cwd=game, input=b'', stdout=subprocess.PIPE,
                                            stderr=subprocess.STDOUT, timeout=120)
                    check(result.returncode == 0, result.stdout.decode(errors='replace'))
                    check(image.read_bytes() == (hd if expected else b'image of the mod'), f'{name}: {step}')
                    left = {p.name for p in (game / 'override').iterdir()}
                    check(left == {'WORLDMAP.MOS', *extra}, f'{name}: {step}: {left}')
            finally:
                (game / 'data').rmdir()  # removes the junction only
            print(f'{name}: HD image {"copied" if wanted else "not copied"} PASSED', flush=True)


if __name__ == '__main__':
    main()
