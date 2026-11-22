"""Convert the alpha.15 legacy V6 lot without modifying release files."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
from time import perf_counter
import zlib

from build import ROOT, compact


RUN = ROOT / 'sprite/.work/registry-v10-v6-20261123-v1'
REMAINING_RUN = ROOT / 'sprite/.work/registry-v10-v7-v9-20261123-v1'
RELEASE = ROOT / 'releases/BG2-HD-Upscale/manifests/content.json'
MEASUREMENTS = ROOT / 'docs/measurements/installer-size-20261122-v1/sprites_all_measure.json'


def input_rows(versions_to_convert=(6,)):
    measurements = json.loads(MEASUREMENTS.read_bytes())
    versions = {Path(path).name: item['version'] for path, item in measurements.items()}
    for row in json.loads(RELEASE.read_bytes())['entries']:
        if row['kind'] == 'sprite' and row['destination'].endswith('.registry'):
            name = Path(row['destination']).name
            if name in versions:
                if versions[name] in versions_to_convert:
                    yield dict(row, legacy_version=versions[name])
            elif 'CompactV10' not in row['model']:
                raise ValueError(f'No format measurement for {name}')


def convert(row, directory):
    path = ROOT / row['source']
    source = path.read_bytes()
    if hashlib.sha256(source).hexdigest().upper() != row['sha256'] or len(source) != row['bytes']:
        raise ValueError(f'Source differs from alpha.15: {path}')
    if struct.unpack_from('<8sII', source) != (b'IEECSXN\0', row['legacy_version'], 2):
        raise ValueError(f'Unexpected legacy format: {path}')
    candidate = compact(source)
    digest = hashlib.sha256(candidate).hexdigest().upper()
    name = f'CreatureSprites-XN-{digest}.registry'
    with (directory / name).open('xb') as stream:
        stream.write(candidate)
    encoder = zlib.compressobj(4, zlib.DEFLATED, -15)
    zip_bytes = len(encoder.compress(candidate)) + len(encoder.flush())
    return {'source': row['source'], 'old_name': path.name, 'new_name': name,
            'old_sha256': row['sha256'], 'new_sha256': digest, 'old_bytes': len(source),
            'new_bytes': len(candidate), 'crc32': zlib.crc32(candidate), 'zip_bytes': zip_bytes}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path)
    cli.add_argument('--remaining', action='store_true', help='Convert V7 and V9 instead of V6')
    cli.add_argument('--jobs', type=int, default=12)
    cli.add_argument('--limit', type=int)
    args = cli.parse_args()
    started = perf_counter()
    rows = list(input_rows((7, 9) if args.remaining else (6,)))[:args.limit]
    if not rows:
        cli.error('empty V6 lot')
    output = args.output or (REMAINING_RUN if args.remaining else RUN)
    directory = output / 'registries'
    directory.mkdir(parents=True, exist_ok=False)
    with (output / 'conversion.jsonl').open('x', encoding='utf-8') as receipt:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for count, result in enumerate(pool.map(lambda row: convert(row, directory), rows), 1):
                receipt.write(json.dumps(result) + '\n')
                if count % 128 == 0 or count == len(rows):
                    receipt.flush()
                    print(f'Converted {count}/{len(rows)} ({perf_counter() - started:.0f} s)', flush=True)


if __name__ == '__main__':
    main()
