"""Verify the V6 conversion with the renderer's native sprite probe."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from time import perf_counter
import zipfile

from build_v6 import RELEASE, REMAINING_RUN, ROOT, RUN, input_rows
import run_creature_sprite_x2 as registry
from workspace_paths import get_path


PROBE = (ROOT / 'engine/InfinityEngine-Enhancer/source-patchee'
         / 'build-sprite-registry-v10-nearest-20261122-v1/Release/iee_sprite_registry_v10_probe.exe')
BATCH_SIZE = 24  # Bound Windows command-line length for hashed absolute paths.


def probe(rows, directory, executable):
    paths = []
    for row in rows:
        paths.extend((ROOT / row['source'], directory / row['new_name']))
    result = subprocess.run([executable, *paths], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(f'{result.returncode}: {result.stderr or result.stdout}')
    counts = [int(value) for value in re.findall(r' frames=(\d+) ', result.stdout)]
    if len(counts) != 2 or counts[0] != counts[1]:
        raise ValueError(f'Unexpected probe output: {result.stdout}')
    return counts[0], result.stdout


def stage_catalog(rows, output):
    entry, = [item for item in json.loads(RELEASE.read_bytes())['entries']
              if item['destination'].endswith('/CreatureSprites-XN.catalog')]
    source = ROOT / entry['source']
    parent = registry.read_sealed_catalog_index(source, entry['sha256'])
    raw = bytearray(source.read_bytes())
    anims, comps, memberships = struct.unpack_from('<III', raw, 16)
    comp_offset = (registry.REGISTRY_CATALOG_HEADER_BYTES
                   + anims * registry.REGISTRY_CATALOG_ANIMATION_ENTRY_BYTES
                   + memberships * registry.REGISTRY_CATALOG_MEMBERSHIP_BYTES)
    shard_offset = comp_offset + comps * registry.REGISTRY_CATALOG_COMPONENT_ENTRY_BYTES
    by_hash = {row['old_sha256']: row for row in rows}
    components = {item['shard_start']: item for item in parent['components'] if item['shard_count'] == 1}
    changed = set()
    delta = 0
    for old in parent['shards']:
        candidate = by_hash.get(old['sha256'])
        if candidate is None:
            continue
        index = old['index']
        if index not in components or old['registry_bytes'] != candidate['old_bytes']:
            raise ValueError(f'Unexpected V6 catalog entry: {old["registry"]}')
        new = dict(old, sha256=candidate['new_sha256'], crc32=candidate['crc32'],
                   registry_bytes=candidate['new_bytes'])
        shard = registry.catalog_shard_entry_bytes(new, output / candidate['new_name'])
        at = shard_offset + index * registry.REGISTRY_CATALOG_SHARD_ENTRY_BYTES
        raw[at:at+len(shard)] = shard
        at = comp_offset + components[index]['index'] * registry.REGISTRY_CATALOG_COMPONENT_ENTRY_BYTES
        raw[at:at+32] = bytes.fromhex(registry.catalog_component_digest(parent['scale'], [shard]))
        struct.pack_into('<Q', raw, at + 64, candidate['new_bytes'])
        delta += candidate['new_bytes'] - candidate['old_bytes']
        changed.add(index)
    if len(changed) != len(rows):
        raise ValueError('Missing V6 source shards in the alpha.15 catalog')
    struct.pack_into('<Q', raw, 56, parent['total_registry_bytes'] + delta)
    digest = hashlib.sha256(raw).hexdigest().upper()
    target = output / source.name
    with target.open('xb') as stream:
        stream.write(raw)
    parsed = registry.read_sealed_catalog_index(target, digest)
    if any(parsed[key] != parent[key] for key in ('directory', 'animations')):
        raise ValueError('Sprite catalog routing changed')
    return {'catalog_sha256': digest, 'catalog_routes_to_v10': sum(
        route['shard_index'] in changed for route in parsed['directory'])}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--run', type=Path)
    cli.add_argument('--remaining', action='store_true', help='Verify V7 and V9 instead of V6')
    cli.add_argument('--probe', type=Path, default=PROBE)
    cli.add_argument('--jobs', type=int, default=8)
    args = cli.parse_args()
    args.run = args.run or (REMAINING_RUN if args.remaining else RUN)
    started = perf_counter()
    rows = [json.loads(line) for line in (args.run / 'conversion.jsonl').read_text(encoding='utf-8').splitlines()]
    expected = {item['sha256'] for item in input_rows((7, 9) if args.remaining else (6,))}
    if len(rows) != len(expected) or {item['old_sha256'] for item in rows} != expected:
        raise ValueError('Incomplete alpha.15 sprite lot')
    directory = args.run / 'registries'
    ordered = sorted(rows, key=lambda row: row['old_bytes'])
    sample = [ordered[(2*i + 1) * len(ordered) // (2*BATCH_SIZE)] for i in range(BATCH_SIZE)]
    _, benchmark = probe(sample, directory, args.probe)
    print(benchmark, flush=True)
    batches = [rows[start:start+BATCH_SIZE] for start in range(0, len(rows), BATCH_SIZE)]
    frames = 0
    with (args.run / 'native-probe.log').open('x', encoding='utf-8') as log:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for count, (decoded, output) in enumerate(pool.map(lambda batch: probe(batch, directory, args.probe), batches), 1):
                frames += decoded
                log.write(output)
                if count % 8 == 0 or count == len(batches):
                    log.flush()
                    print(f'Verified {min(count * BATCH_SIZE, len(rows))}/{len(rows)} '
                          f'({perf_counter() - started:.0f} s)', flush=True)
    root = get_path('installer_backup_root', required=True) / 'installateur/0.1.0-alpha.15'
    baseline = (root / 'volume-ui-deflate-test-20261122-v1'
                / 'BG2HD-0.1.0-alpha.15-windows-local-ui-deflate-test.zip')
    with zipfile.ZipFile(baseline) as archive:
        members = {Path(info.filename).name: info.compress_size for info in archive.infolist()
                   if info.filename.endswith('.registry.compact')}
    old_zip = sum(members[row['old_name'] + '.compact'] for row in rows)
    new_zip = sum(row['zip_bytes'] for row in rows)
    result = {'verified_registries': len(rows), 'verified_frames': frames,
              'installed_old_bytes': sum(row['old_bytes'] for row in rows),
              'installed_v10_bytes': sum(row['new_bytes'] for row in rows),
              'zip_old_payload_bytes': old_zip, 'zip_v10_payload_bytes': new_zip,
              'projected_zip_bytes': baseline.stat().st_size - old_zip + new_zip,
              'benchmark_24_registries': benchmark.splitlines(),
              'verification_seconds': round(perf_counter() - started, 2)}
    result.update(stage_catalog(rows, directory))
    with (args.run / 'verification.json').open('x', encoding='utf-8') as report:
        json.dump(result, report, indent=2)
        report.write('\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
