"""Repackage the EEex30 candidate with the exact two in-game-validated SPHINCT packs."""

import argparse
import json
from pathlib import Path
import re

from build_volume_candidate import MOD, ROOT, TP2, installed_sizes, json_bytes, relative, require, sha_bytes
from repack_local_candidate import repack


ZONES = {'AR0516': 3002, 'AR0517': 3181}
REGISTRY = 'AreaAnimations-X4.registry'
RECEIPT_SHA256 = '8A9AE443DD581E5D895F7A19693C98A77A42EC8E95961407CEC295453AD3EAA4'
SOURCE = ROOT / 'pipeline/recipes/sphinct-x4-release-20261123-v1/run'


def project_packs(base, build, game, receipt):
    content_member = f'{MOD}content.json'
    components_member = f'{MOD}components.json'
    release_member = f'{MOD}release.json'
    optimization_member = f'{MOD}optimization-release.json'
    content, components, release, optimization = (
        json.loads(base.read(name))
        for name in (content_member, components_member, release_member, optimization_member)
    )
    rows = content['entries']
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    sections = re.split(r'(?m)(?=^BEGIN )', tp2)
    updates, removed = {}, set()
    require(len(receipt['areas']) == len(ZONES), 'Unexpected validated zones')
    for zone, component_id in ZONES.items():
        rec = receipt['areas'][zone]
        prefix = f'iee-assets/areas/{zone}'
        index_destination = f'iee-assets/area-animation-pack/{zone}.index'
        reg_row, = [row for row in rows if row['destination'] == f'{prefix}/{REGISTRY}']
        idx_row, = [row for row in rows if row['destination'] == index_destination]
        require(reg_row['component_id'] == idx_row['component_id'] == component_id
                and reg_row['sha256'] == rec['registry_before']
                and idx_row['sha256'] == rec['index_before'], f'Parent pack differs: {zone}')
        group = f'bg2hd/payload/{reg_row["payload_group"]}'
        index_member = f'{group}/{zone}.index'
        require(sha_bytes(base.read(index_member)) == rec['index_before']
                and sha_bytes(base.read(f'{group}/{REGISTRY}')) == rec['registry_before'],
                f'Parent member differs: {zone}')
        installed = game / prefix
        registry = (installed / REGISTRY).read_bytes()
        require(sha_bytes(registry) == rec['registry_after'], f'Tested registry differs: {zone}')
        staged = SOURCE / zone
        staged.mkdir(parents=True, exist_ok=True)

        def stage(name, data, digest, scale, model):
            path = staged / name
            path.write_bytes(data)
            updates[f'{group}/{name}'] = data
            return dict(source=relative(path), source_run=relative(staged),
                        bytes=len(data), sha256=digest, scale=scale, model=model)

        mixed = zone == 'AR0516'
        reg_row.update(stage(REGISTRY, registry, rec['registry_after'], 4,
                             'AreaAnimationRuntimeV4MixedScale' if mixed else 'AreaAnimationRuntimeV4'))
        rows.remove(idx_row)
        removed.add(index_member)
        position, = [i for i, block in enumerate(sections)
                     if re.search(rf'(?m)^  DESIGNATED {component_id}$', block)]
        block = sections[position]
        old_copy = f'  COPY_LARGE ~{index_member}~ ~{index_destination}~\n'
        require(block.count(old_copy) == 1, f'Missing TP2 archive rule: {zone}')
        remove_stale_index = (f'  ACTION_IF FILE_EXISTS ~{index_destination}~ THEN BEGIN\n'
                              f'    DELETE ~{index_destination}~\n'
                              '  END\n')
        label = f'{zone} area animations ({"mixed x2/x4" if mixed else "x4"})'
        block = block.replace(f'{zone} area animations (x2)', label, 1)
        block = block.replace(old_copy, remove_stale_index, 1).rstrip()
        copies = []
        for name, frame in sorted(rec['frames'].items()):
            require(re.fullmatch(r'AAX4-[A-Z0-9]+-frame\d+\.rgba', name), f'Invalid frame name: {name}')
            data = (installed / name).read_bytes()
            require(len(data) == frame['bytes'] and sha_bytes(data) == frame['sha256'],
                    f'Tested frame differs: {zone}/{name}')
            properties = stage(name, data, frame['sha256'], frame['scale'], 'AreaAnimationLooseRGBA')
            destination = f'{prefix}/{name}'
            rows.append(reg_row | properties | {'destination': destination})
            copies.append(f'  COPY_LARGE ~{group}/{name}~ ~{destination}~')
        sections[position] = block + '\n' + '\n'.join(copies) + '\n\n'
        component, = [row for row in components['components'] if row['id'] == component_id]
        component['name'] = label

    content['generated_by'] = 'tools/package_sphinct_x4.py'
    release['content_scope']['animations'] = (
        '234 zones, registres V4. Archive partagée x2 et packs locaux AR0516/AR0517 '
        'avec SPHINCT x4 validé en jeu.')
    optimization['areas']['sphinct_x4'] = {
        'zones': list(ZONES), 'accepted_copy_receipt_sha256': RECEIPT_SHA256,
        'storage': 'loose', 'validation': 'user-ingame-accepted',
    }
    destinations, kind_sizes = installed_sizes(rows)
    optimization['installed'].update(destinations=destinations, by_kind=kind_sizes,
                                      content_bytes=sum(kind_sizes.values()))
    updates.update({TP2: ''.join(sections).encode(), content_member: json_bytes(content),
                    components_member: json_bytes(components), release_member: json_bytes(release),
                    optimization_member: json_bytes(optimization)})
    new_members = set(updates) - set(base.namelist())
    build.update(content_entries=len(rows), content_manifest_sha256=sha_bytes(updates[content_member]),
                 archive_payload_files=build['archive_payload_files'] + len(new_members) - len(removed),
                 installed_payload=optimization['installed'])
    return updates, removed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('tested_game', type=Path)
    parser.add_argument('receipt', type=Path)
    args = parser.parse_args()
    raw = args.receipt.read_bytes()
    require(sha_bytes(raw) == RECEIPT_SHA256, 'Unexpected in-game test receipt')
    receipt = json.loads(raw)
    repack(args.source, args.output, project=lambda base, build: project_packs(
        base, build, args.tested_game, receipt))


if __name__ == '__main__':
    main()
