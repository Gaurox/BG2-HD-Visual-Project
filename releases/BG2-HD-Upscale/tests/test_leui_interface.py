"""Component 120 with the packaged WeiDU: shared images with the original menu and with LeUI's menu."""
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT / 'pipeline/scripts')]
import bg2lib
import project_leui_interface as leui
import project_oh5000_fixpack as oh5000

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r3-area-animations-x2-splash.json'
LEUI = ROOT / 'backups/compat-tests/2026-12-05-leui-v491/lefreuts-enhanced-ui-bg2ee-skin-4.9.1.zip'
ORIGINAL_MENU = b"menu { label { bam 'BIGLOGO' frame lua 'logoFrame' } }\n"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(game, action):
    result = subprocess.run([str(game / 'setup-fixture.exe'), '--noautoupdate', '--language', '0', '--no-exit-pause',
                             '--skip-at-view', action, '120'], cwd=game, input=b'', stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=120)
    check(result.returncode == 0, result.stdout.decode(errors='replace'))


def main():
    with ZipFile(ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']) as parent, ZipFile(LEUI) as mod, \
            tempfile.TemporaryDirectory(prefix='bg2hd-leui-') as temp:
        metadata, other = {}, {}
        candidate = leui.project(parent, metadata)
        oh5000.project(parent, metadata)
        oh5000.project(parent, other)
        leui.project(parent, other)
        check(metadata == other, 'the two lots depend on their order')
        before = json.loads(parent.read(leui.RUNTIME))
        after = json.loads(metadata[leui.RUNTIME])
        rows = [[r for r in doc['renderer']['startup_loading']['refresh_components'] if r['component_id'] == 120][0]['files']
                for doc in (before, after)]
        check({k: v for k, v in rows[0].items() if k not in candidate['unpinned']} == rows[1], 'refresh pins')
        # Same copies as the parent, once each.
        copies = [sorted(re.findall(r'COPY_LARGE (~[^~]+~ ~[^~]+~)', data.decode())) for data in
                  (parent.read(leui.TP2), metadata[leui.TP2])]
        check(copies[0] == copies[1], 'component copies')

        block = re.search(r'(?s)BEGIN @100120\n.*?(?=\nBEGIN @)', metadata[leui.TP2].decode()).group(0)
        guard = re.search(r'(?s)  INCLUDE ~bg2hd/tools/leui-interface.*?\n  END\n', block).group(0)
        rest = [line for line in block.replace(guard, '').splitlines() if '~override/' in line and 'COPY_LARGE' in line][:3]
        pairs = re.findall(r'COPY_LARGE ~([^~]+)~ ~override/([^~]+)~', guard + '\n'.join(rest))
        hd = {name.upper(): parent.read(source) for source, name in pairs}
        shared = {name.split('/')[-1].upper() for name in candidate['files']}
        images = {name.split('/')[-1].upper(): mod.read(name) for name in mod.namelist()
                  if name.startswith('LeUI/copy/') and name.split('/')[-1].upper() in shared}
        menu = next(mod.read(name) for name in mod.namelist() if name.upper().endswith('/UI.MENU'))
        check(set(images) == shared, 'LeUI inventory')
        for case, start, expected in (
                ('original', {'UI.MENU': ORIGINAL_MENU}, hd),
                ('leui', {'UI.MENU': menu, **images}, {n: d for n, d in hd.items() if n not in shared})):
            game = pathlib.Path(temp) / case
            for folder in ('override', 'lang/en_US', 'fixture', 'bg2hd/tools'):
                (game / folder).mkdir(parents=True)
            (game / 'setup-fixture.exe').write_bytes(parent.read('setup-bg2hd.exe'))
            for path in ('chitin.key', 'lang/en_US/dialog.tlk'):
                (game / path).write_bytes((pathlib.Path(bg2lib.GAME_DIR) / path).read_bytes())
            (game / 'weidu.conf').write_text('lang_dir = en_US\n', encoding='ascii')
            for source, _ in pairs:
                (game / source).parent.mkdir(parents=True, exist_ok=True)
                (game / source).write_bytes(parent.read(source))
            (game / candidate['member']).write_bytes(metadata[candidate['member']])
            (game / 'fixture/fixture.tp2').write_text(
                'BACKUP ~fixture/backup~\nAUTHOR ~BG2HD test~\nAUTO_EVAL_STRINGS\nBEGIN ~UI~\nDESIGNATED 120\n'
                + guard + '\n'.join(rest) + '\n', encoding='ascii', newline='\n')
            for name, data in start.items():
                (game / 'override' / name).write_bytes(data)
            state = lambda: {p.name.upper(): p.read_bytes() for p in (game / 'override').iterdir()}
            for step in ('install', 'reinstall'):
                invoke(game, '--force-install-list')
                check(state() == {**start, **expected}, f'{case}: {step}')
            invoke(game, '--force-uninstall-list')
            check(state() == start, f'{case}: uninstall')
            print(f'{case}: install, reinstall, uninstall PASSED', flush=True)


if __name__ == '__main__':
    main()
