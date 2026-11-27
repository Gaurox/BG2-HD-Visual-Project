"""Verify the accepted GUIBG assets and project the component 120 package delta."""

import argparse
import hashlib
import json
from pathlib import Path


release = Path(__file__).resolve().parents[1]
workspace = release.parents[1]
selection = 'interface/menus-options-bg2ee/background-imagegen-20261127-v1/manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pinned(record, field='path', normalize_lf=False):
    data = (workspace / record[field]).read_bytes()
    if normalize_lf:
        data = data.replace(b'\r\n', b'\n')
    if len(data) != record['bytes'] or sha(data) != record['sha256'].lower():
        raise ValueError(f"Candidate input differs: {record[field]}")
    return data


def prepare(output):
    manifest = json.loads((workspace / selection).read_bytes())
    pinned(manifest['reference'])
    plan = manifest['release']
    patch = pinned(plan['menu_patch'], normalize_lf=True)
    registry = plan['registry']
    baseline = pinned(registry['source'])
    rows = registry['appended_rows']
    page_ids = {row.split()[0] for row in rows}
    baseline_ids = {row.split()[0] for row in baseline.decode('ascii').splitlines() if row.strip()}
    if len(page_ids) != len(rows) or page_ids & baseline_ids:
        raise ValueError('Background page overlaps the UI atlas registry')
    merged = baseline.rstrip(b'\r\n') + b'\n' + ('\n'.join(rows) + '\n').encode('ascii')
    if len(merged) != registry['merged_bytes'] or sha(merged) != registry['merged_sha256']:
        raise ValueError('Merged UI atlas registry differs')

    content = json.loads((release / 'manifests/content.json').read_bytes())['entries']
    indexed = {row['destination'].lower(): row for row in content}
    current = indexed[registry['destination'].lower()]
    if current['sha256'].lower() != registry['source']['sha256'] or current['component_id'] != plan['component_id']:
        raise ValueError('Current content manifest uses another UI atlas registry')
    assets = {}
    for item in plan['files']:
        destination = item['destination']
        if destination.lower() in indexed or destination in assets:
            raise ValueError(f'Duplicate candidate destination: {destination}')
        assets[destination] = pinned(item, 'source')
    assets[registry['destination']] = merged

    if output:
        output.mkdir(parents=True, exist_ok=False)
        delta = []
        for destination, data in assets.items():
            member = f"bg2hd/payload/{plan['payload_group']}/{Path(destination).name}"
            path = output / member
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            delta.append(dict(archive_path=member, destination=destination,
                              bytes=len(data), sha256=sha(data)))
        patch_path = output / plan['menu_patch_archive_path']
        patch_path.parent.mkdir(parents=True, exist_ok=True)
        patch_path.write_bytes(patch)
        (output / 'content-delta.json').write_text(json.dumps(dict(
            component_id=plan['component_id'], replace_destination=registry['destination'],
            menu_patch=plan['menu_patch_archive_path'], files=delta), indent=2) + '\n', encoding='utf-8')
    print(f'{len(assets)} payload entries and the WeiDU patch verified')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, help='New directory for the local package delta')
    prepare(parser.parse_args().output)
