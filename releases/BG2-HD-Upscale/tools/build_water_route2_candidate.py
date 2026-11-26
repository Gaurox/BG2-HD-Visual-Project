"""Repackage alpha.16 with the exact pages accepted by its Route 2 registry."""

import argparse
import json
from pathlib import Path
import re
import zipfile

from build_alpha16 import VERSION as PARENT, verify_zip, write_file
from build_volume_candidate import (BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, checksums,
                                    installed_sizes, json_bytes, relative, require, sha,
                                    sha_bytes, transfer_entry)
from workspace_paths import get_path


VERSION = f'{PARENT}-water-route2.1'
REGISTRY = ROOT / 'pipeline/water/requests/ar6300-water-30fps-20260929-v4/registry-v3.json'
HISTORICAL_PAYLOAD = RELEASE / 'bg2hd/payload-allvalidated'
SHARED_PAGES = 'bg2hd/payload/map-shared-pages/'


def water_resources(registry):
    resources = {}
    for entry in registry['entries']:
        wed, base, overlay = (entry[key] for key in ('wed', 'base_tis', 'overlay'))
        files = [(f"{wed['resref']}.wed", wed['sha256'], None),
                 (f"{base['resref']}.tis", base['sha256'], base['bytes']),
                 (f"{overlay['tis_resref']}.tis", overlay['tis_sha256'], overlay['tis_bytes'])]
        files.extend((f"{page['resref']}.pvrz", page['sha256'], page['bytes'])
                     for page in base['pages'] + overlay['pages'])
        for name, digest, size in files:
            key = f'override/{name.lower()}'
            evidence = digest.upper(), size
            require(resources.setdefault(key, evidence) == evidence, f'Conflicting water evidence: {key}')
    return resources


def project(base, expected, base_sha):
    manifest_names = ('release', 'content', 'payload-layout', 'runtime-compatibility',
                      'release-reconciliation', 'optimization-release')
    manifests = {name: json.loads(base.read(f'{MOD}{name}.json')) for name in manifest_names}
    release, content, layout, runtime, reconciliation, optimization = (
        manifests[name] for name in manifest_names)
    require(release['version'] == PARENT, 'Wrong parent release')
    water_runtime = runtime['renderer']['map_water_runtime']
    registry_bytes = REGISTRY.read_bytes()
    registry = json.loads(registry_bytes)
    require(sha_bytes(registry_bytes) == water_runtime['registry_sha256'], 'Wrong Route 2 registry')
    engine = base.read('bg2hd/renderer/InfinityEngine-Enhancer.dll')
    require(sha_bytes(engine) == water_runtime['dll_sha256']
            and water_runtime['build_contract'].encode('ascii') in engine, 'Wrong Route 2 renderer')
    resources = water_resources(registry)

    rows = content['entries']
    water_rows = [row for row in rows if row['destination'].lower() in resources]
    require(len(water_rows) == len(resources)
            and {row['destination'].lower() for row in water_rows} == resources.keys(),
            'Water resources missing or repeated in the inventory')
    by_destination = {row['destination'].lower(): row for row in water_rows}
    changed = {}
    for dest, row in by_destination.items():
        digest, size = resources[dest]
        if (row['sha256'], row['bytes'] if size is not None else None) != (digest, size):
            require(row['kind'] == 'map' and dest.endswith('.pvrz')
                    and row['model'].endswith('+PVRZ-RDO-T32'), f'Unexpected resource change: {dest}')
            changed[dest] = row
    require(len(registry['entries']) == 188 and len(resources) == 526 and len(changed) == 212,
            'Expected alpha.16 water regression inventory differs')

    files, removed, verified = {}, set(), set()
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    sections = re.split(r'(?m)(?=^BEGIN )', tp2)

    def replace_copy(component, match):
        member, destination = match.groups()
        key = destination.lower()
        if key not in resources:
            return match.group()
        row = by_destination[key]
        require(component == row['component_id'] and key not in verified
                and expected[member] == row['sha256']
                and base.getinfo(member).file_size == row['bytes'], f'Unexpected source rule: {destination}')
        verified.add(key)
        if key not in changed:
            return match.group()
        layout_key = f'{component}/{destination}'
        require(layout['map_copy_sources'][layout_key] == member and member.startswith(SHARED_PAGES),
                f'Unexpected shared page rule: {destination}')
        digest, size = resources[key]
        historical = HISTORICAL_PAYLOAD / row['payload_group'] / Path(destination).name
        require(historical.stat().st_size == size and sha(historical) == digest,
                f'Historical page differs: {historical}')
        replacement = f'{SHARED_PAGES}{digest}.PVRZ'
        if replacement in expected:
            require(expected[replacement] == digest and base.getinfo(replacement).file_size == size,
                    f'Shared historical page differs: {replacement}')
        else:
            files.setdefault(replacement, (historical, digest))
        removed.add(member)
        layout['map_copy_sources'][layout_key] = replacement
        row.update(source=relative(historical), source_run=relative(historical.parent),
                   bytes=size, sha256=digest, model=row['model'].removesuffix('+PVRZ-RDO-T32'))
        return f'  COPY_LARGE ~{replacement}~ ~{destination}~'

    for i, block in enumerate(sections):
        if designation := re.search(r'(?m)^  DESIGNATED (\d+)$', block):
            component = int(designation[1])
            sections[i] = COPY.sub(lambda match: replace_copy(component, match), block)
    tp2, count = re.subn(rf'(?m)^VERSION ~{re.escape(PARENT)}~$', f'VERSION ~{VERSION}~', ''.join(sections))
    require(count == 1 and verified == resources.keys(), 'Incomplete TP2 water projection')
    referenced = {source for source, _ in COPY.findall(tp2)}
    removed.difference_update(referenced)
    require(all(row['sha256'] == resources[key][0] for key, row in by_destination.items()),
            'Water manifest still disagrees with the registry')

    water = dict(restored_pages=len(changed), registry_entries=len(registry['entries']),
                 registry_resources=len(resources), registry_sha256=sha_bytes(registry_bytes),
                 verification='exact registry bytes; in-game visual check pending')
    reconciliation['water'].update(decision='restore-exact-route2-registry-pages', route2_restoration=water)
    evidence = json_bytes(reconciliation)
    water_runtime['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    release['version'] = VERSION
    release['content_scope']['maps'] = release['content_scope']['maps'].replace(
        'Pages PVRZ RDO T=32, géométrie x4 conservée.',
        'Pages PVRZ RDO T=32 hors des 212 pages Route 2 rétablies à leurs octets historiques. Géométrie x4 conservée.')
    release['blocking_conditions'].append('restored-route2-water-ingame-validation-pending')
    content['generated_by'] = 'tools/build_water_route2_candidate.py'
    destinations, by_kind = installed_sizes(rows)
    install = optimization['installed']
    extra_bytes = sum(by_kind.values()) - install['content_bytes']
    install.update(destinations=destinations, content_bytes=sum(by_kind.values()), by_kind=by_kind,
                   baseline_content_bytes=install['content_bytes'],
                   baseline_renderer_manifest_bytes=install['renderer_manifest_bytes'])
    optimization.update(version=VERSION, parent_version=PARENT, parent_zip_sha256=base_sha,
                        route2_restoration=water)
    optimization['qa_scope'] += ' Restored Route 2 resources checked against the exact registry; visual QA pending.'
    optimization['maps']['changed_destinations'] -= len(changed)
    optimization['maps']['unique_inputs'] -= len({row['sha256'] for row in changed.values()})
    optimization['changed_rows'] = {'map_rows': len(changed)}

    blocks = {f'{MOD}{name}.json': json_bytes(data) for name, data in manifests.items()}
    blocks[TP2] = tp2.encode()
    blocks['BUILD-STATUS.txt'] = (f'BG2 HD Visual Project {VERSION}\n'
                                  'LOCAL CANDIDATE. Route 2 pages restored; game lifecycle pending.\n').encode()
    build = json.loads(base.read(BUILD))
    members = (set(base.namelist()) - removed) | files.keys()
    build.update(version=VERSION, source_archive_sha256=base_sha,
                 content_manifest_sha256=sha_bytes(blocks[f'{MOD}content.json']),
                 archive_payload_files=sum(name.startswith('bg2hd/payload/') for name in members),
                 installed_payload=install, validated_in_game=False)
    blocks[BUILD] = json_bytes(build)
    changelog = base.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    blocks['CHANGELOG.md'] = (changelog[0].rstrip() + f'\n\n## {VERSION} — candidat local\n\n'
                              '- Rétablit 212 pages PVRZ pour le registre eau Route 2 du moteur livré.\n'
                              '- Vérification des 526 ressources du registre; contrôle visuel en jeu en attente.\n\n'
                              + changelog[1].lstrip()).encode()
    return blocks, files, removed, water | {'installed_delta_bytes': extra_bytes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'build'))
    args = parser.parse_args()
    dist = get_path('installer_backup_root', required=True) / 'installateur'
    base_path = dist / PARENT / 'volume-20261123-v1' / f'BG2HD-{PARENT}-windows-local-alpha-deflate.zip'
    target = dist / VERSION / 'water-route2-v1' / f'BG2HD-{VERSION}-windows-local-alpha-deflate.zip'
    base_sha = base_path.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()
    with zipfile.ZipFile(base_path) as base:
        expected = checksums(base)
        blocks, files, removed, water = project(base, expected, base_sha)
    print(json.dumps(water, indent=2), flush=True)
    if args.action == 'plan':
        return

    partial = target.with_suffix('.partial.zip')
    sidecar = target.with_suffix('.zip.sha256')
    receipt = target.with_name('verification.json')
    require(not any(path.exists() for path in (target, partial, sidecar, receipt)),
            'Candidate run directory already contains output')
    require(sha(base_path) == base_sha, 'Parent ZIP SHA-256 differs')
    target.parent.mkdir(parents=True, exist_ok=True)
    replaced = blocks.keys() | files.keys() | removed | {CHECKS}
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(partial, 'x') as out:
        for i, member in enumerate(sorted(base.infolist(), key=lambda entry: entry.header_offset), 1):
            if member.filename not in replaced:
                transfer_entry(base, out, member)
            if i % 5000 == 0:
                print(f'{i} parent ZIP entries processed', flush=True)
        for name in removed:
            expected.pop(name)
        for name, (path, digest) in files.items():
            write_file(out, name, path, digest)
            expected[name] = digest
        for name, data in blocks.items():
            out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
            expected[name] = sha_bytes(data)
        out.writestr(CHECKS, ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())),
                     compress_type=zipfile.ZIP_DEFLATED)
    verify_zip(partial, expected)
    digest = sha(partial)
    result = dict(version=VERSION, zip_bytes=partial.stat().st_size, zip_sha256=digest,
                  parent_zip_sha256=base_sha, sha256_verified_members=len(expected), water=water)
    partial.rename(target)
    sidecar.write_text(f'{digest}  {target.name}\n', encoding='ascii')
    receipt.write_bytes(json_bytes(result))
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
