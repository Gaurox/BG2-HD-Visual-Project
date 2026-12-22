import hashlib
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

RELEASE = pathlib.Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
import bg2lib

PATCH_ROOT = RELEASE / 'release-inputs/map-script-reinstall-20261222-v1'
WEIDU = RELEASE / 'release-inputs/weidu/setup-bg2hd.exe'
CASES = (
    (2650, 'AR2100.BCS', 'ar2100-shaft', 'ar2100-shaft-release-candidate.json'),
    (3290, 'AR1504.BCS', 'ar1504-trap', 'ar1504-trap-release-candidate.json'),
    (3370, 'PPCRUS1.BCS', 'ar1512-trap', 'ar1512-trap-release-candidate.json'),
    (3960, 'AR3021.BCS', 'ar3021-eggs', 'ar3021-eggs-release-candidate.json'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def invoke(game, action, component, success=True):
    args = [str(game / 'setup-fixture.exe'), '--noautoupdate', '--language', '0',
            '--no-exit-pause', '--skip-at-view', action, str(component)]
    result = subprocess.run(args, cwd=game, input=b'', stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=60)
    log = game / 'WeiDU.log'
    installed = log.exists() and re.search(
        rf'(?im)^~FIXTURE[/\\\\]FIXTURE\.TP2~\s*#0\s*#{component}(?:\s|$)',
        log.read_text(encoding='utf-8', errors='replace')) is not None
    if action == '--force-install-list':
        check(installed == success, result.stdout.decode(errors='replace'))
    else:
        check(not installed, result.stdout.decode(errors='replace'))
    if success:
        check(result.returncode == 0, result.stdout.decode(errors='replace'))


def fixture(game, component, name, patch):
    game.mkdir()
    shutil.copyfile(WEIDU, game / 'setup-fixture.exe')
    shutil.copyfile(pathlib.Path(bg2lib.GAME_DIR) / 'chitin.key', game / 'chitin.key')
    (game / 'lang/en_US').mkdir(parents=True)
    shutil.copyfile(pathlib.Path(bg2lib.GAME_DIR) / 'lang/en_US/dialog.tlk', game / 'lang/en_US/dialog.tlk')
    (game / 'weidu.conf').write_text('lang_dir = en_US\n', encoding='ascii')
    (game / 'override').mkdir()
    (game / 'fixture').mkdir()
    (game / 'fixture/patch.tph').write_bytes(patch)
    (game / 'fixture/fixture.tp2').write_text(
        f'BACKUP ~fixture/backup~\nAUTHOR ~BG2HD test~\nBEGIN ~{name}~\n'
        f'DESIGNATED {component}\nINCLUDE ~fixture/patch.tph~\n', encoding='ascii')
    return game / 'override' / name


def main():
    import json
    bifs, resources = bg2lib.load_key()
    with tempfile.TemporaryDirectory(prefix='bg2hd-map-reinstall-') as temp:
        for component, name, patch_name, manifest in CASES:
            contract = json.loads((RELEASE / 'manifests' / manifest).read_text())['game_patch']
            name_key = name.split('.')[0]
            locator = next(loc for res, kind, loc in resources if res.upper() == name_key and kind == 1007)
            stock, _ = bg2lib.resolve_resource(bifs, locator)
            check(sha(stock) == contract['stock_sha256'].upper(), f'{name} stock hash')
            patch = (PATCH_ROOT / (patch_name + '.tph')).read_bytes().replace(b'\r\n', b'\n')
            game = pathlib.Path(temp) / f'{component}-normal'
            target = fixture(game, component, name, patch)
            target.write_bytes(stock)
            invoke(game, '--force-install-list', component)
            hd = target.read_bytes()
            check(sha(hd) == contract['expected_vanilla_result_sha256'].upper(), f'{name} result hash')
            invoke(game, '--force-install-list', component)
            check(target.read_bytes() == hd, f'{name} normal reinstall')
            invoke(game, '--force-uninstall-list', component)
            check(target.read_bytes() == stock, f'{name} stock restoration')

            orphan = pathlib.Path(temp) / f'{component}-orphan'
            target = fixture(orphan, component, name, patch)
            target.write_bytes(hd)
            invoke(orphan, '--force-install-list', component)
            check(target.read_bytes() == hd, f'{name} orphan reinstall')
            invoke(orphan, '--force-uninstall-list', component)
            check(target.read_bytes() == hd, f'{name} preexisting override preserved')

            # A duplicate original block is ambiguous and must fail safely.
            first = re.search(rb'SPRINT\s+\w+\s+~([^~]+)~', patch).group(1)
            conflict = pathlib.Path(temp) / f'{component}-conflict'
            target = fixture(conflict, component, name, patch)
            ambiguous = stock + first
            target.write_bytes(ambiguous)
            invoke(conflict, '--force-install-list', component, success=False)
            check(target.read_bytes() == ambiguous, f'{name} conflict restoration')
            print(f'{name}: stock, reinstall, uninstall, orphan, conflict PASSED', flush=True)


if __name__ == '__main__':
    main()
