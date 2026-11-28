"""Carry the accepted AR0516 occlusion pack into successors of alpha.19."""

from pathlib import Path
import json
import re
import zipfile

from build_volume_candidate import COPY, MOD, RELEASE, TP2, installed_sizes, json_bytes, require, sha_bytes
from workspace_paths import get_path


def version_order(version):
    core, _, suffix = version.partition('-')
    alpha = re.match(r'alpha\.(\d+)(?:\D|$)', suffix)
    return (*map(int, core.split('.')), int(alpha[1]) if alpha else float('inf'))


def payload_member(row):
    return f'bg2hd/payload/{row["payload_group"]}/{Path(row["destination"]).name}'


def project_ar0516_sphinct(base, build, metadata, removed, expected):
    working = json.loads((RELEASE / 'manifests/release.json').read_bytes())
    path = working['content_scope']['required_ar0516_sphinct_candidate']
    candidate_bytes = (RELEASE / path).read_bytes().replace(b'\r\n', b'\n')
    candidate = json.loads(candidate_bytes)
    if version_order(build['version']) <= version_order(candidate['after_version']):
        return

    def read(name):
        return metadata[name] if name in metadata else base.read(name)

    area = candidate['area']
    component_id = candidate['component_id']
    pack = candidate['pack']
    content_name = f'{MOD}content.json'
    content = json.loads(read(content_name))
    component_rows = [row for row in content['entries'] if row['component_id'] == component_id]
    area_prefix = f'iee-assets/areas/{area}/'
    registry_path = f'{area_prefix}AreaAnimations-X4.registry'
    registry, = [row for row in component_rows if row['destination'] == registry_path]
    index_path = pack['remove_index']
    index = [row for row in component_rows if row['destination'] == index_path]
    blocks = re.split(r'(?m)(?=^BEGIN )', read(TP2).decode('utf-8-sig').replace('\r\n', '\n'))
    position, = [i for i, block in enumerate(blocks) if re.search(rf'(?m)^  DESIGNATED {component_id}$', block)]
    block = blocks[position]
    title = f'{area} area animations (mixed x2/x4)'
    remove_index = (f'  ACTION_IF FILE_EXISTS ~{index_path}~ THEN BEGIN\n'
                    f'    DELETE ~{index_path}~\n'
                    '  END\n')

    if index:
        index_row, = index
        require(registry['sha256'] == pack['discarded_x2_registry_sha256']
                and index_row['sha256'] == pack['discarded_x2_index_sha256'],
                f'Unexpected pack to replace: {area}')
        source = candidate['source']
        root, _, relative = source['archive'].removeprefix('config://').partition('/')
        donor_path = get_path(root, required=True) / relative
        with zipfile.ZipFile(donor_path) as donor:
            donor_content = donor.read(content_name)
            require(sha_bytes(donor_content) == source['content_manifest_sha256'],
                    f'Unexpected validated archive inventory: {area}')
            selected = [row for row in json.loads(donor_content)['entries'] if row['component_id'] == component_id]
            old_members = {payload_member(row) for row in component_rows}
            new_members = {payload_member(row) for row in selected}
            for row in selected:
                member = payload_member(row)
                data = donor.read(member)
                require((len(data), sha_bytes(data)) == (row['bytes'], row['sha256']), f'Invalid donor asset: {member}')
                metadata[member] = data

        obsolete = old_members - new_members
        require(obsolete == {payload_member(index_row)}, f'Unexpected obsolete files for {area}')
        for member in obsolete:
            expected.pop(member, None)
            metadata.pop(member, None)
        removed.update(obsolete)
        index_copy = f'  COPY_LARGE ~{payload_member(index_row)}~ ~{index_path}~\n'
        require(block.count(index_copy) == 1, f'Expected one x2 index install rule for {area}')
        copies = ''.join(f'  COPY_LARGE ~{payload_member(row)}~ ~{row["destination"]}~\n'
                         for row in selected if payload_member(row) not in old_members)
        block = block.replace(index_copy, remove_index + copies, 1)
        blocks[position] = re.sub(r'^BEGIN ~[^~]+~', f'BEGIN ~{title}~', block, count=1)
        metadata[TP2] = ''.join(blocks).encode('utf-8')

        component_rows = selected
        content['entries'] = [row for row in content['entries'] if row['component_id'] != component_id] + selected
        metadata[content_name] = json_bytes(content)
        components_name = f'{MOD}components.json'
        components = json.loads(read(components_name))
        component, = [row for row in components['components'] if row['id'] == component_id]
        component['name'] = title
        metadata[components_name] = json_bytes(components)

        optimization_name = f'{MOD}optimization-release.json'
        optimization = json.loads(read(optimization_name))
        destinations, kind_sizes = installed_sizes(content['entries'])
        size_fields = dict(destinations=destinations, by_kind=kind_sizes, content_bytes=sum(kind_sizes.values()))
        optimization['installed'].update(size_fields)
        build['installed_payload'].update(size_fields)
        metadata[optimization_name] = json_bytes(optimization)
        build['archive_payload_files'] += len(new_members) - len(old_members)
        build.update(content_entries=len(content['entries']), content_manifest_sha256=sha_bytes(metadata[content_name]))

    inventory = sorted((row['destination'], row['bytes'], row['sha256']) for row in component_rows)
    require(len(inventory) == pack['files'] and sha_bytes(json_bytes(inventory)) == pack['inventory_sha256'],
            f'Unapproved {area} animation pack')
    registry, = [row for row in component_rows if row['destination'] == registry_path]
    require(registry['sha256'] == pack['registry_sha256'], f'Unapproved {area} x4 registry')
    require(sum(row['scale'] == 4 and row['destination'].startswith(area_prefix + 'AAX4-SPHINCT-frame')
                for row in component_rows) == pack['sphinct_x4_frames'], f'Incomplete {area} SPHINCT x4 frames')
    copy_rules = {destination: source for source, destination in COPY.findall(block)}
    require(remove_index in block and index_path not in copy_rules, f'{area} must remove the x2 index')
    for row in component_rows:
        member = payload_member(row)
        digest = sha_bytes(metadata[member]) if member in metadata else expected.get(member)
        require(row['payload_group'] == candidate['payload_group']
                and copy_rules.get(row['destination']) == member and digest == row['sha256'],
                f'Missing or invalid {area} package payload: {member}')

    occlusion = candidate['occlusion']
    wed, = [row for row in content['entries'] if row['destination'] == occlusion['wed']]
    wed_member = payload_member(wed)
    wed_digest = sha_bytes(metadata[wed_member]) if wed_member in metadata else expected.get(wed_member)
    require(wed['sha256'] == wed_digest == occlusion['wed_sha256'], f'Unapproved {area} occlusion WED')
    runtime = json.loads(read(f'{MOD}runtime-compatibility.json'))
    require(runtime['owned_ini_keys']['core-steam']['Shaders'].get(occlusion['core_ini_key']) == 'true',
            f'{area} requires native occlusion in Core')
    map_opening_name = f'{MOD}map-opening-install.json'
    if map_opening_name in metadata or map_opening_name in base.NameToInfo:
        variants = json.loads(read(map_opening_name))['variants']
        variant, = [row for row in variants if row['wed'] == area]
        require((variant['wedHash'], variant['patchedHash'])
                == (occlusion['wed_sha256'], occlusion['map_opening_wed_sha256']),
                f'Unapproved {area} map opening WED')

    release_name = f'{MOD}release.json'
    release = json.loads(read(release_name))
    if path not in release['manifest_files']:
        release['manifest_files'].append(path)
    release['content_scope']['required_ar0516_sphinct_candidate'] = path
    metadata[release_name] = json_bytes(release)
    metadata[f'{MOD}{Path(path).name}'] = candidate_bytes
