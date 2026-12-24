"""Windows graphics preference: the packaged script sets, keeps and removes it on a small copy of the game."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import winreg
from zipfile import ZipFile

RELEASE = Path(__file__).resolve().parents[1]
ROOT = RELEASE.parents[1]
sys.path[:0] = [str(RELEASE / 'tools'), str(ROOT / 'pipeline/scripts')]
import bg2lib
import prepare_final_r7_area_x2 as r7
import project_gpu_preference as lot
from build_volume_candidate import MOD, sha_bytes

KEY = r'Software\Microsoft\DirectX\UserGpuPreferences'
STEAM = 'bg2hd/tools/bg2hd-steam.ps1'
OURS = 'GpuPreference=2;'


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def preference(name, value=False):
    """Read the value of an executable; a text writes it and None deletes it."""
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, KEY, 0, winreg.KEY_ALL_ACCESS) as key:
        if value:
            winreg.SetValueEx(key, str(name), 0, winreg.REG_SZ, value)
        try:
            if value is None:
                winreg.DeleteValue(key, str(name))
            return winreg.QueryValueEx(key, str(name))[0]
        except FileNotFoundError:
            return None


def extract(parent, metadata, package):
    for name in parent.namelist():
        if name.startswith(('bg2hd/tools/', 'bg2hd/renderer/', 'bg2hd/startup/', MOD)) and not name.endswith('/'):
            (package / name).parent.mkdir(parents=True, exist_ok=True)
            (package / name).write_bytes(metadata[name] if name in metadata else parent.read(name))


def fake_game(folder, official):
    source = Path(bg2lib.GAME_DIR)
    executable, = [source / name for name in ('Baldur.exe', 'BaldurReal.exe')
                   if (source / name).is_file() and sha_bytes((source / name).read_bytes()) == official][:1]
    folder.mkdir()
    shutil.copyfile(executable, folder / 'Baldur.exe')
    names = ['chitin.key', 'InfinityLoader.exe', 'InfinityLoader.ini', 'EEex.dll', 'EEex.ini', 'lang/en_US/dialog.tlk',
             'EEex/copy/EEex_scripts/EEex_UncapFPS_Patch.lua']
    for name in names:
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, folder / name)
    (folder / 'EEex_scripts').mkdir()
    shutil.copyfile(folder / names[-1], folder / 'EEex_scripts/EEex_UncapFPS_Patch.lua')
    (folder / 'steam_appid.txt').write_text('257350', encoding='ascii')
    (folder / 'WeiDU.log').write_text('~EEEX/EEEX.TP2~ #0 #0\n~EEEX/EEEX.TP2~ #0 #1\n', encoding='ascii')
    return folder


def main():
    receipt, source = r7.parent_inputs()
    with ZipFile(source) as parent, tempfile.TemporaryDirectory(prefix='bg2hd-gpu-') as temporary:
        temp = Path(temporary).resolve()
        _, _, metadata, _ = r7.projection(parent, receipt['archive']['sha256'])
        check(metadata[STEAM].isascii(), 'script not ASCII')
        extract(parent, metadata, temp / 'package')
        official = json.loads(metadata[MOD + 'runtime-compatibility.json'])['target_game']['sha256']
        (temp / 'desktop').mkdir()

        def run(action, game):
            result = subprocess.run(['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                                     '-File', str(temp / 'package' / STEAM), '-Action', action, '-GameRoot', str(game),
                                     '-DesktopPath', str(temp / 'desktop'), '-SkipProcessCheck'],
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
            check(result.returncode == 0, f'{action}: ' + result.stdout.decode(errors='replace'))

        def state(game):
            return json.loads((game / 'bg2hd/state/steam-launcher.json').read_text('utf-8-sig'))

        # name: value before, value installed, value chosen by the player afterwards, value after removal
        cases = {
            'absent': (None, OURS, None, None),
            'player-choice': ('GpuPreference=1;', 'GpuPreference=1;', None, 'GpuPreference=1;'),
            'player-automatic': ('GpuPreference=0;', 'GpuPreference=0;', None, 'GpuPreference=0;'),
            'player-same-choice': (OURS, OURS, None, OURS),
            'other-setting': ('SwapEffectUpgradeEnable=1;', 'SwapEffectUpgradeEnable=1;' + OURS, None, 'SwapEffectUpgradeEnable=1;'),
            'changed-later': (None, OURS, 'GpuPreference=1;', 'GpuPreference=1;'),
        }
        def play(name):
            before, installed, chosen, after = cases[name]
            game = fake_game(temp / f"{name} d'été", official)
            real = game / 'BaldurReal.exe'
            try:
                if before:
                    preference(real, before)
                for step in ('install', 'reinstall'):
                    run('Install', game)
                    check(preference(real) == installed, f'{name}, {step}: {preference(real)}')
                check(state(game)['phase'] == 'installed', f'{name}: not installed')
                if chosen:
                    preference(real, chosen)
                    run('Install', game)
                run('Uninstall', game)
                check(preference(real) == after, f'{name}, removal: {preference(real)}')
                check(state(game)['phase'] == 'eeex-retained' and not state(game).get('gpu_preference'), f'{name}: state')
                if name == 'absent':
                    run('Install', game)
                    check(preference(real) == OURS, 'second installation')
                    run('Uninstall', game)
                    check(preference(real) is None, 'second removal')
            finally:
                preference(real, None)
            shutil.rmtree(game)
            print(f'{name} PASSED', flush=True)

        with ThreadPoolExecutor(3) as pool:
            list(pool.map(play, cases))

        # Registry refused: warning only, the installation still ends normally.
        script = temp / 'package' / STEAM
        text = script.read_text('ascii')
        script.write_text(text.replace(r"$gpuKey='Software\Microsoft", "$gpuKey='" + 'x' * 300 + r'\Microsoft'), 'ascii')
        game = fake_game(temp / 'refused', official)
        run('Install', game)
        check(state(game)['phase'] == 'installed' and preference(game / 'BaldurReal.exe') is None, 'refused registry')
        run('Uninstall', game)
        print('registry refused PASSED', flush=True)


if __name__ == '__main__':
    main()
