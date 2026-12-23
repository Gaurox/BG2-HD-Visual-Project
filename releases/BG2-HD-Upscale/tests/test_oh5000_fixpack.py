"""Component 2340 with the packaged WeiDU: original, Fixpack and foreign OH5000 plans."""
import json
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT / 'pipeline/scripts')]
import bg2lib
from project_oh5000_fixpack import TP2, project

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(game, action):
    result = subprocess.run([str(game / 'setup-fixture.exe'), '--noautoupdate', '--language', '0', '--no-exit-pause',
                             '--skip-at-view', action, '2340'], cwd=game, input=b'', stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=120)
    check(result.returncode == 0, result.stdout.decode(errors='replace'))


def fixpack_plan(stock):
    wed = bytearray(stock)
    overlay, = struct.unpack_from('<I', wed, 16)
    tilemap, = struct.unpack_from('<I', wed, overlay + 16)
    for cell in range(37 * 29):
        struct.pack_into('<H', wed, tilemap + cell * 10, cell)
    return bytes(wed), tilemap


def main():
    bifs, resources = bg2lib.load_key()
    locator = next(loc for res, kind, loc in resources if res.upper() == 'OH5000' and kind == 0x3E9)
    stock, _ = bg2lib.resolve_resource(bifs, locator)
    fixpack, tilemap = fixpack_plan(stock)
    foreign = bytearray(fixpack)
    foreign[tilemap + 10:tilemap + 12], foreign[tilemap + 20:tilemap + 22] = fixpack[tilemap + 20:tilemap + 22], fixpack[tilemap + 10:tilemap + 12]
    archive = ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']
    with ZipFile(archive) as parent, tempfile.TemporaryDirectory(prefix='bg2hd-oh5000-') as temp:
        metadata = {}
        project(parent, metadata)
        text = metadata[TP2].decode()
        block = re.search(r'(?s)BEGIN @102340\n.*?(?=\nBEGIN @)', text).group(0)
        block = ''.join(line + '\n' for line in block.splitlines() if 'REQUIRE_' not in line).replace('BEGIN @102340', 'BEGIN ~OH5000~')
        sources = lambda part, prefix: {name.upper(): parent.read(source) for source, name in re.findall(
            r'COPY_LARGE ~([^~]+)~ ~override/([^~]+)~', part) if name.upper().startswith(prefix)}
        own = sources(block, 'O')
        twin = sources(metadata['bg2hd/tools/oh5000-fixpack.tph'].decode(), 'O')
        ar0903 = sources(re.search(r'(?s)BEGIN @102290\n.*?(?=\nBEGIN @)', text).group(0), 'A')
        check({n.replace('OH5000', 'AR0903').replace('O5000', 'A0903'): d for n, d in twin.items()} == ar0903, 'AR0903 mapping')
        check(len(own) == 16 and len(twin) == 17, 'page inventory')
        members = set(re.findall(r'~(bg2hd/payload/[^~]+)~', block + metadata['bg2hd/tools/oh5000-fixpack.tph'].decode()))
        for name, plan, expected in (('original', stock, own), ('fixpack', fixpack, {**own, **twin}),
                                     ('foreign', bytes(foreign), own)):
            game = pathlib.Path(temp) / name
            for folder in ('override', 'lang/en_US', 'fixture', 'bg2hd/tools'):
                (game / folder).mkdir(parents=True)
            (game / 'setup-fixture.exe').write_bytes(parent.read('setup-bg2hd.exe'))
            for path in ('chitin.key', 'lang/en_US/dialog.tlk'):
                (game / path).write_bytes((pathlib.Path(bg2lib.GAME_DIR) / path).read_bytes())
            (game / 'weidu.conf').write_text('lang_dir = en_US\n', encoding='ascii')
            for member in members:
                (game / member).parent.mkdir(parents=True, exist_ok=True)
                (game / member).write_bytes(parent.read(member))
            (game / 'bg2hd/tools/oh5000-fixpack.tph').write_bytes(metadata['bg2hd/tools/oh5000-fixpack.tph'])
            (game / 'fixture/fixture.tp2').write_text(
                f'BACKUP ~fixture/backup~\nAUTHOR ~BG2HD test~\nAUTO_EVAL_STRINGS\n{block}', encoding='ascii', newline='\n')
            before = {'O500000.PVRZ': b'previous page', 'OH5000.WED': plan}
            for file, data in before.items():
                (game / 'override' / file).write_bytes(data)
            state = lambda: {p.name.upper(): p.read_bytes() for p in (game / 'override').iterdir()}
            wanted = {**before, **expected}
            for step in ('install', 'reinstall'):
                invoke(game, '--force-install-list')
                check(state() == wanted, f'{name}: {step}')
            invoke(game, '--force-uninstall-list')
            check(state() == before, f'{name}: uninstall')
            print(f'{name}: install, reinstall, uninstall PASSED', flush=True)


if __name__ == '__main__':
    main()
