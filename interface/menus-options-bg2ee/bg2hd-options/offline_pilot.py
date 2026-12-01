"""Exercise the two alpha.19 content switches after the active game session exits."""

import argparse
import hashlib
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import psutil

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / 'pipeline/scripts'))
from workspace_paths import get_path


MAP = 1580
MAP_DECOR = 3002
MOVIES = 4300
MAP_OPENING = 6000
SWITCHES = {MAP, MAP_DECOR, MOVIES}
GAME_PROCESSES = {'baldur.exe', 'baldurreal.exe', 'infinityloader.exe', 'infinityloader-console.exe'}
MOD = 'bg2hd/bg2hd.tp2'
CONFIG = 'InfinityEngine-Enhancer.ini'


def game_processes(game):
    result = []
    for process in psutil.process_iter(['name', 'exe']):
        name = process.info['name']
        if not name or name.lower() not in GAME_PROCESSES:
            continue
        executable = process.info['exe']
        if executable is None or Path(executable).resolve().parent == game:
            result.append(process)
    return result


def installed(game):
    log = (game / 'WeiDU.log').read_text(encoding='utf-8-sig', errors='replace')
    return [
        (name.replace('\\', '/').lower(), int(language), int(component))
        for name, language, component in re.findall(r'(?m)^~([^~\r\n]+)~\s*#(\d+)\s*#(\d+)', log)
    ]


def owned_paths(snapshot, component):
    backup = snapshot / 'bg2hd' / 'backup' / str(component)
    mappings = dict(
        row.split('TB#"SPACE"', 1)
        for row in (backup / f'MAPPINGS.{component}').read_text(encoding='utf-8-sig').splitlines()
        if row
    )
    return {
        path: mappings.get(path)
        for path in (backup / f'UNINSTALL.{component}').read_text(encoding='utf-8-sig').splitlines()
        if path
    }


def digest(path):
    if not path.is_file():
        return None
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').digest()


def verify(game, baseline, enabled, map_paths, movie_paths):
    for path, previous in (map_paths | movie_paths).items():
        expected = baseline / path if enabled else baseline / previous if previous else None
        if digest(game / path) != (digest(expected) if expected else None):
            raise RuntimeError(f'Unexpected resource after change: {path}')

    alias = 'override/ZV0516.TIS'
    if digest(game / alias) != (digest(baseline / alias) if enabled else None):
        raise RuntimeError('AR0516 quick-opening tileset is inconsistent with the switch')

    now = installed(game)
    before = installed(baseline)
    affected = SWITCHES | {MAP_OPENING}
    unaffected = lambda rows: [row for row in rows if row[0] != MOD or row[2] not in affected]
    if unaffected(now) != unaffected(before):
        raise RuntimeError('Unrelated WeiDU entries or their order changed')
    active = {component for name, _, component in now if name == MOD}
    if active & SWITCHES != (SWITCHES if enabled else set()) or MAP_OPENING not in active:
        raise RuntimeError('Unexpected WeiDU component state')
    if enabled:
        for path in ('chitin.key', 'EEex_scripts/EEex_UncapFPS.lua'):
            if digest(game / path) != digest(baseline / path):
                raise RuntimeError(f'Map opening did not return to the original bytes: {path}')


def run_weidu(game, language, action, components, output):
    if game_processes(game):
        raise RuntimeError('BG2EE or InfinityLoader opened before the next change')
    options = ['--noautoupdate', '--skip-at-view', '--no-exit-pause', '--language', str(language)]
    command = [str(game / 'setup-bg2hd.exe'), *options, f'--force-{action}-list', *map(str, components)]
    print(f'{action} {", ".join(map(str, components))}', flush=True)
    result = subprocess.run(command, cwd=game, stdout=output, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f'WeiDU {action} {components} exited with code {result.returncode}')


def apply(game, baseline, enabled, output):
    before = installed(game)
    active = {component: language for name, language, component in before if name == MOD}
    if MAP_OPENING not in active or (set(active) & SWITCHES) != (set() if enabled else SWITCHES):
        raise RuntimeError('Pilot requires both switches in the opposite state and component 6000 active')

    original_config = (game / CONFIG).read_bytes()
    map_paths = owned_paths(baseline, MAP) | owned_paths(baseline, MAP_DECOR)
    movie_paths = owned_paths(baseline, MOVIES)
    if len(map_paths) < 2 or len(movie_paths) != 40:
        raise RuntimeError('Verified alpha.19 rollback files are missing')

    language = active[MAP_OPENING]
    try:
        run_weidu(game, language, 'uninstall', [MAP_OPENING], output)
        if enabled:
            run_weidu(game, language, 'install', [MAP, MOVIES], output)
            run_weidu(game, language, 'install', [MAP_DECOR], output)
        else:
            run_weidu(game, language, 'uninstall', [MOVIES, MAP], output)
        run_weidu(game, language, 'install', [MAP_OPENING], output)
        verify(game, baseline, enabled, map_paths, movie_paths)
    finally:
        config = game / CONFIG
        if not config.is_file() or config.read_bytes() != original_config:
            stage = game / (CONFIG + '.offline-pilot.tmp')
            with stage.open('xb') as stream:
                stream.write(original_config)
            os.replace(stage, config)
        print('Renderer preferences preserved', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', choices=('off', 'on'))
    parser.add_argument('--snapshot', type=Path, required=True)
    args = parser.parse_args()
    game = get_path('bg2ee_game_root', required=True).resolve()
    baseline = args.snapshot.resolve()
    if not baseline.is_relative_to(REPO / 'backups') or baseline.name != 'before':
        raise RuntimeError('Expected the pilot recovery snapshot inside backups')
    for path in ('chitin.key', 'WeiDU.log', CONFIG, 'bg2hd/backup/6000/UNINSTALL.6000'):
        if not (baseline / path).is_file():
            raise RuntimeError(f'Missing recovery snapshot file: {path}')
    if not game_processes(game):
        raise RuntimeError('Start this pilot from an open BG2EE session')

    work = baseline.parent
    lock = work / 'pending.lock'
    with lock.open('x') as pending:
        pending.write(args.target + '\n')
    try:
        with (work / f'weidu-{args.target}.log').open('xb') as output:
            print('Pending. Waiting for BG2EE, InfinityLoader and the Steam launcher to close.', flush=True)
            while game_processes(game):
                time.sleep(0.5)
            print('All game processes closed. Applying...', flush=True)
            apply(game, baseline, args.target == 'on', output)
            print(f'Completed {args.target}. Resources and WeiDU state verified.', flush=True)
    finally:
        lock.unlink()


if __name__ == '__main__':
    main()
