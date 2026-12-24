"""EET lot with the packaged WeiDU and renderer script: same result as the parent on BG2EE, EET files kept on EET."""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT / 'pipeline/scripts')]
import bg2lib
import project_eet_compatibility as eet

RECEIPT = RELEASE / 'manifests/local-archive-1.0.0-r5-area-animations-x2-splash.json'
STOCK_LUA = 'EEex/copy/EEex_scripts/EEex_UncapFPS_Patch.lua'
ACTIVE_LUA = 'EEex_scripts/EEex_UncapFPS_Patch.lua'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def run(command, game):
    result = subprocess.run(command, cwd=game, input=b'', stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    check(result.returncode == 0, result.stdout.decode(errors='replace'))
    return result.stdout.decode(errors='replace')


def files(game, *folders):
    return {p.relative_to(game).as_posix().lower(): p.read_bytes()
            for folder in folders for p in (game / folder).rglob('*') if p.is_file()}


def components(tp2, candidate):
    """The guarded lines, exactly as shipped, one component per original component."""
    images = [name for name in candidate['kept_images']]
    text = 'BACKUP ~fixture/backup~\nAUTHOR ~BG2HD test~\nAUTO_EVAL_STRINGS\n'
    pairs = []
    for number, targets in ((120, images), (4300, [*candidate['renamed_movies'], *candidate['renamed_movies'].values()])):
        block, = re.findall(rf'(?ms)^BEGIN @{100000 + number}\n.*?(?=^BEGIN @|\Z)', tp2)
        kept, lines = [], block.splitlines(True)
        for index, line in enumerate(lines):
            copy = re.fullmatch(r' *COPY_LARGE ~([^~]+)~ ~([^~]+)~\n', line)
            if copy and copy[2] in targets:
                pairs.append(copy.groups())
            elif not (re.search(r'~eet~|^  END ELSE BEGIN', line) or
                      (line.strip() == 'END' and re.fullmatch(r' *COPY_LARGE .*\n', lines[index - 1]) and
                       re.search(r'~eet~|END ELSE', lines[index - 2]))):
                continue
            kept.append(line)
        text += f'BEGIN ~C{number}~\nDESIGNATED {number}\nREQUIRE_PREDICATE GAME_IS ~bg2ee eet~ ~wrong game~\n' + ''.join(kept)
    return text, pairs


def weidu(parent, candidate, tp2, temp, on_eet):
    text, pairs = components(tp2, candidate)
    game = temp / ('weidu-eet' if on_eet else 'weidu-bg2ee')
    for folder in ('override', 'movies', 'lang/en_US', 'fixture'):
        (game / folder).mkdir(parents=True)
    (game / 'setup-fixture.exe').write_bytes(parent.read('setup-bg2hd.exe'))
    for path in ('chitin.key', 'lang/en_US/dialog.tlk'):
        shutil.copyfile(pathlib.Path(bg2lib.GAME_DIR) / path, game / path)
    (game / 'weidu.conf').write_text('lang_dir = en_US\n', encoding='ascii')
    (game / 'fixture/fixture.tp2').write_text(text, encoding='ascii', newline='\n')
    source = {target: name for name, target in pairs}
    for name in set(source.values()):
        (game / name).parent.mkdir(parents=True, exist_ok=True)
        (game / name).write_bytes(parent.read(name))
    for name in candidate['renamed_movies']:
        (game / name).write_bytes(b'dummy or original')
    if on_eet:
        (game / 'override/EET.flag').write_bytes(b'EET')
        for name in candidate['renamed_movies'].values():
            (game / name).write_bytes(b'original')
    start = files(game, 'override', 'movies')
    written = candidate['renamed_movies'].values() if on_eet else [*candidate['kept_images'], *candidate['renamed_movies']]
    expected = {**start, **{name.lower(): parent.read(source[name]) for name in written}}
    command = [str(game / 'setup-fixture.exe'), '--noautoupdate', '--language', '0', '--no-exit-pause', '--skip-at-view']
    for step in ('install', 'reinstall'):
        run([*command, '--force-install-list', '120', '4300'], game)
        check(files(game, 'override', 'movies') == expected, f'{game.name}: {step}')
    run([*command, '--force-uninstall-list', '120', '4300'], game)
    check(files(game, 'override', 'movies') == start, f'{game.name}: uninstall')
    print(f'{game.name}: install, reinstall, uninstall PASSED', flush=True)


def renderer(parent, candidate, metadata, temp, on_eet):
    game, package = temp / ('renderer-eet' if on_eet else 'renderer-bg2ee'), temp / 'package'
    stock = (pathlib.Path(bg2lib.GAME_DIR) / STOCK_LUA).read_bytes()
    for name, data in {STOCK_LUA: stock, ACTIVE_LUA: stock, candidate['kept_shader']: b'original shader'}.items():
        (game / name).parent.mkdir(parents=True, exist_ok=True)
        (game / name).write_bytes(data)
    if on_eet:
        (game / 'override/EET.flag').write_bytes(b'EET')
    if not package.exists():
        for name in parent.namelist():
            if name.startswith('bg2hd/renderer/') and not name.endswith('/') or name == eet.MOD + 'renderer-bundle.json':
                (package / name).parent.mkdir(parents=True, exist_ok=True)
                (package / name).write_bytes(parent.read(name))
        for name in candidate['tools']:
            (package / name).parent.mkdir(parents=True, exist_ok=True)
            (package / name).write_bytes(metadata[name])
    folders = ('override', 'EEex_scripts')
    start = files(game, *folders)
    command = ['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
               str(package / 'bg2hd/tools/bg2hd-renderer.ps1'), '-GameRoot', str(game), '-Action']
    for step in ('Test', 'Install', 'Test', 'Install'):
        run([*command, step], game)
    state = json.loads((game / 'bg2hd/state/renderer-files.json').read_text('utf-8-sig'))
    rows = json.loads(parent.read(eet.MOD + 'renderer-bundle.json').decode('utf-8-sig'))['files']
    shader = candidate['kept_shader']
    owned = {row['path'] for row in state['files']}
    check(owned == {row['path'] for row in rows} - {'InfinityEngine-Enhancer.sample.ini'} - ({shader} if on_eet else set())
          | {ACTIVE_LUA}, f'{game.name}: owned files')
    check((game / shader).read_bytes() == (b'original shader' if on_eet else parent.read(f'bg2hd/renderer/{shader}')),
          f'{game.name}: film shader')
    run([*command, 'Restore'], game)
    check(files(game, *folders) == start, f'{game.name}: restore')
    print(f'{game.name}: install, rerun, restore PASSED', flush=True)


def profile(metadata, temp):
    """EET plays with its own profile folder; the installer must neither read nor create the BG2EE one."""
    script = metadata['bg2hd/tools/Install-BG2HD.ps1'].decode('utf-8-sig').replace('\r\n', '\n')
    function, = re.findall(r'(?ms)^function Get-BG2HDGameProfilePath.*?^}\n', script)
    probe = temp / 'profile.ps1'
    probe.write_text(function + 'Get-BG2HDGameProfilePath $args[0]\n', encoding='utf-8-sig')
    for game, name in (('renderer-bg2ee', "Baldur's Gate II - Enhanced Edition"),
                       ('renderer-eet', "Baldur's Gate - Enhanced Edition Trilogy")):
        shown = run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(probe), str(temp / game)], temp)
        check(pathlib.PureWindowsPath(shown.strip()).parts[-2:] == (name, 'Baldur.lua'), f'{game}: {shown}')
    print('profile folder PASSED', flush=True)


def language(parent, candidate, metadata, temp):
    """WeiDU keeps `lang_dir` in lower case: component names must still follow the game language."""
    manifests = temp / 'manifests'
    manifests.mkdir()
    (manifests / 'languages.json').write_bytes(parent.read(eet.MOD + 'languages.json'))
    tool = temp / 'selection.ps1'
    tool.write_bytes(metadata['bg2hd/tools/bg2hd-install-selection.ps1'])
    probe = temp / 'language.ps1'
    probe.write_text("function Read-Json([string]$Path) { Get-Content -LiteralPath $Path -Raw -Encoding utf8 | ConvertFrom-Json }\n"
                     f". '{tool}'\n"
                     "foreach ($code in 'fr_fr', 'fr_FR', 'ko_kr', 'en_US', 'xx_xx', '') {\n"
                     f"    Read-BG2HDInstallLanguage '{temp / 'absent.log'}' '{manifests}' $code -Automatic\n}}\n", encoding='utf-8-sig')
    shown = run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(probe)], temp).split()
    check(shown == ['1', '1', '7', '0', '0', '0'], f'component language: {shown}')
    print('component language PASSED', flush=True)


def main():
    with ZipFile(ROOT / json.loads(RECEIPT.read_bytes())['archive']['path']) as parent, \
            tempfile.TemporaryDirectory(prefix='bg2hd-eet-') as folder:
        temp, metadata = pathlib.Path(folder), {}
        candidate = eet.project(parent, metadata)
        old, new = parent.read(eet.TP2).decode(), metadata[eet.TP2].decode()
        # Without the EET lines, the script is the parent's: BG2EE keeps every other action unchanged.
        plain = re.sub(r'(?m)^ *ACTION_IF GAME_IS ~eet~ THEN BEGIN\n.*\n  END ELSE BEGIN\n  (.*\n)  END\n', r'\1', new)
        plain = re.sub(r'(?m)^ *ACTION_IF NOT GAME_IS ~eet~ THEN BEGIN\n  (.*\n) *END\n', r'\1', plain)
        check(plain.replace('GAME_IS ~bg2ee eet~', 'GAME_IS ~bg2ee~') == old, 'unexpected TP2 change')
        print('script: only EET guards added PASSED', flush=True)
        for on_eet in (False, True):
            weidu(parent, candidate, new, temp, on_eet)
            renderer(parent, candidate, metadata, temp, on_eet)
        profile(metadata, temp)
        language(parent, candidate, metadata, temp)


if __name__ == '__main__':
    main()
