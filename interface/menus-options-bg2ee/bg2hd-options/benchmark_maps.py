"""Measure disabling and restoring the installed map selection on a disposable copy."""

import argparse
import json
import re
import time
from pathlib import Path

import offline_pilot as pilot


def owned_paths(snapshot, components):
    paths = {}
    seen = set()
    for mod, _, component in pilot.installed(snapshot):
        if mod != pilot.MOD or component not in components:
            continue
        for path, previous in pilot.owned_paths(snapshot, component).items():
            if path.lower() not in seen:
                seen.add(path.lower())
                paths[path] = previous
    return paths


def inspect(snapshot):
    entries = pilot.installed(snapshot)
    active = {i for mod, _, i in entries if mod == pilot.MOD}
    component_manifest = snapshot / 'bg2hd/manifests/components.json'
    rows = json.loads(component_manifest.read_text(encoding='utf-8-sig'))['components']
    maps = {r['id'] for r in rows if re.fullmatch(r'map-(ar|oh)\d{4}', r['label'])} & active
    dependencies = {}
    tp2 = (snapshot / 'bg2hd/bg2hd.tp2').read_text(encoding='utf-8-sig')
    for section in re.split(r'(?m)^BEGIN ', tp2)[1:]:
        identifier = re.search(r'(?m)^\s*DESIGNATED\s+(\d+)', section)
        if identifier:
            dependencies[int(identifier[1])] = set(map(int, re.findall(
                r'(?im)^\s*REQUIRE_COMPONENT\s+~bg2hd[/\\]bg2hd\.tp2~\s+~(\d+)~', section)))
    closure = maps.copy()
    while True:
        followers = {i for i in active - closure if dependencies.get(i, set()) & closure}
        if not followers:
            break
        closure.update(followers)
    return entries, maps, closure - maps


def verify(game, baseline, enabled, entries, affected, paths):
    expected = entries if enabled else [r for r in entries if r[0] != pilot.MOD or r[2] not in affected]
    actual = pilot.installed(game)
    if sorted(actual) != sorted(expected):
        raise RuntimeError('Unexpected WeiDU components')
    unaffected = lambda records: [r for r in records if r[0] != pilot.MOD or r[2] not in affected]
    if unaffected(actual) != unaffected(entries):
        raise RuntimeError('Order of unrelated WeiDU components changed')
    for path, previous in paths.items():
        target = baseline / path if enabled else baseline / previous if previous else None
        if pilot.digest(game / path) != (pilot.digest(target) if target else None):
            raise RuntimeError(f'Unexpected resource: {path}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('copy', type=Path)
    args = parser.parse_args()
    game = args.copy.resolve()
    if not game.is_relative_to(pilot.REPO / 'backups') or game.name != 'maps-bench':
        raise RuntimeError('Benchmark requires the disposable maps-bench copy')
    baseline = game.parent / 'before'
    entries, maps, followers = inspect(baseline)
    if pilot.installed(game) != entries or not maps:
        raise RuntimeError('Benchmark copy does not match the baseline')
    language = next(lang for mod, lang, i in entries if mod == pilot.MOD and i == pilot.MAP_OPENING)
    affected = maps | followers | {pilot.MAP_OPENING}
    paths = owned_paths(baseline, maps | followers | {pilot.MAP_OPENING})
    print(f'{len(maps)} maps, {len(followers)} dependent components, {len(paths)} files.', flush=True)
    before_ini = (game / pilot.CONFIG).read_bytes()
    for enabled in (False, True):
        target = 'on' if enabled else 'off'
        start = time.monotonic()
        with (game.parent / f'maps-bench-{target}.log').open('xb') as output:
            if enabled:
                pilot.run_weidu(game, language, 'install', sorted(maps), output)
                if followers:
                    pilot.run_weidu(game, language, 'install', sorted(followers), output)
                pilot.run_weidu(game, language, 'install', [pilot.MAP_OPENING], output)
            else:
                pilot.run_weidu(game, language, 'uninstall', [pilot.MAP_OPENING], output)
                pilot.run_weidu(game, language, 'uninstall', sorted(maps | followers, reverse=True), output)
        print(f'WeiDU {target}: {time.monotonic() - start:.1f} seconds', flush=True)
        if (game / pilot.CONFIG).read_bytes() != before_ini:
            raise RuntimeError('Unrelated renderer configuration changed')
        verify(game, baseline, enabled, entries, affected, paths)
        print(f'Verified {target}: selected resources and unrelated install order.', flush=True)


if __name__ == '__main__':
    main()
