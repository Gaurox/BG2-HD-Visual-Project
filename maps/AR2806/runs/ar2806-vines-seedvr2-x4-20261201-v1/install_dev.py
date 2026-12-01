import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from prepare_runtime import REPO, RUN, SPECS


sys.path.insert(0, str(REPO / 'engine/InfinityEngine-Enhancer/source-patchee/tools'))
from install_renderer_candidate import (
    FileSnapshot, atomic_copy, ensure_game_stopped, running_game_processes, snapshot_file,
    validate_current_water_contract, validate_dll, validate_game_root, write_json_atomic,
)


GAME = Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition")
ASSET_ROOT = Path('iee-assets/bridge-transition')
LEGACY_RUN = RUN.parent / 'ar2806-vines-20261130-v1/media.json'
BASE_BACKUP = REPO / 'backups/bridge-transition/ALL-GOP24-20261130T230313482093Z/installation.json'
VINE2_QA = REPO / 'maps/AR2806/qa/ar2806-vine2-x4-20261130-v1.json'


def load(path):
    return json.loads(path.read_bytes())


def snapshot_from_record(record):
    return FileSnapshot(record['bytes'], record['sha256'].upper())


def canonical_game_file(game, relative):
    target = game / relative
    if target.resolve(strict=True) != target or target.is_symlink():
        raise RuntimeError(f'Chemin Steam dev inattendu : {target}')
    return target


def install(renderer_sha256):
    game = validate_game_root(GAME)
    ensure_game_stopped(running_game_processes)
    dll_path = canonical_game_file(game, Path('InfinityEngine-Enhancer.dll'))
    renderer = validate_dll(dll_path)
    if renderer.sha256 != renderer_sha256.upper():
        raise RuntimeError(f'DLL commune inattendue : {renderer.sha256}')
    validate_current_water_contract(dll_path)

    before_records = {entry['path']: entry['after'] for entry in load(BASE_BACKUP)['files']}
    legacy = load(LEGACY_RUN)['assets']
    vine2 = load(VINE2_QA)
    untouched = {dll_path: renderer}
    for asset in ('VINE1', 'VINE2', 'VINE3', 'VINE4'):
        for name in ('closed.bgra', 'open.bgra', 'matte.alpha', 'open.wav'):
            path = canonical_game_file(game, ASSET_ROOT / 'AR2806' / asset / name)
            state = snapshot_file(path)
            baseline_hash = legacy[asset]['assets'][name].upper()
            if asset == 'VINE2' and name == 'open.wav':
                baseline_hash = vine2['audio']['sha256']
            if state.sha256 != baseline_hash:
                raise RuntimeError(f'Fichier compagnon divergent : {path}')
            untouched[path] = state
    untouched[canonical_game_file(game, ASSET_ROOT / 'AR2806/VINE2/open.mp4')] = \
        snapshot_from_record(vine2['runtime_video'])

    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    backup = REPO / 'backups/bridge-transition' / f'AR2806-vines-x4-{timestamp}'
    plan = []
    records = {}
    for asset, (width, height, count, _) in SPECS.items():
        artifact = RUN / 'runtime' / asset
        data = load(artifact / 'video.json')
        assert data['size'] == [width, height] and data['frames'] == count and data['fps'] == 24
        source = artifact / 'open.mp4'
        after = snapshot_from_record(data)
        assert snapshot_file(source) == after
        relative = Path('AR2806') / asset / 'open.mp4'
        target = canonical_game_file(game, ASSET_ROOT / relative)
        before = snapshot_from_record(before_records[relative.as_posix()])
        if snapshot_file(target) != before:
            raise RuntimeError(f'Vidéo Steam dev divergente : {target}')
        saved = backup / 'before' / relative
        plan.append((source, target, saved, before, after))
        records[asset] = {'game_path': (ASSET_ROOT / relative).as_posix(),
                          'backup_path': saved.relative_to(backup).as_posix(),
                          'before': asdict(before), 'after': asdict(after)}

    assert all(snapshot_file(path) == state for path, state in untouched.items())
    backup.mkdir(parents=True, exist_ok=False)
    for _, target, saved, before, _ in plan:
        saved.parent.mkdir(parents=True, exist_ok=True)
        atomic_copy(target, saved, before)
    ensure_game_stopped(running_game_processes)
    assert snapshot_file(dll_path) == renderer

    replaced = []
    try:
        for source, target, saved, before, after in plan:
            assert snapshot_file(target) == before
            atomic_copy(source, target, after)
            replaced.append((target, saved, before, after))
        assert all(snapshot_file(target) == after for target, _, _, after in replaced)
        assert all(snapshot_file(path) == state for path, state in untouched.items())
        receipt = {
            'schema': 'bg2-ar2806-vine-dev-install-v1',
            'game': str(game), 'renderer': asdict(renderer),
            'renderer_contract': 'AR2806 native 4x video, fade in and out 500 ms',
            'files': records,
            'unchanged': {path.relative_to(game).as_posix(): asdict(data)
                          for path, data in untouched.items()},
        }
        receipt_path = backup / 'installation.json'
        write_json_atomic(receipt_path, receipt)
        assert load(receipt_path) == receipt
    except BaseException:
        for target, saved, before, after in reversed(replaced):
            if snapshot_file(target) != after:
                print(f'Restauration manuelle depuis {saved} requise pour {target}', file=sys.stderr)
                continue
            atomic_copy(saved, target, before)
        raise
    print(receipt_path.relative_to(REPO).as_posix())


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('renderer_sha256')
    install(parser.parse_args().renderer_sha256)
