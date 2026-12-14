"""Assemble the post-r5 Windows beta from the verified Steam development inputs."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import re
import runpy
import struct
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo
import zlib

from build_volume_candidate import (
    BUILD, CHECKS, COPY, DLL, MOD, RELEASE, ROOT, TP2, ZIP_EPOCH,
    checksums, installed_sizes, json_bytes, require, sha, sha_bytes, transfer_entry, write_changed,
)
from prepare_beta1 import project_renderer
from project_ar2804_waterfall import project_ar2804_waterfall, verify_ar2804_waterfall_archive
from repack_local_candidate import verify_headers, verify_water_projection

sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from run_creature_sprite_x2 import read_sealed_catalog_index
from workspace_paths import get_path

CONTENT = MOD + 'content.json'
RUNTIME = MOD + 'runtime-compatibility.json'
OPTIMIZATION = MOD + 'optimization-release.json'
BUNDLE = MOD + 'renderer-bundle.json'
COMPONENTS = MOD + 'components.json'
REGISTRY = 'AreaAnimations-X4.registry'
AREA_PACK = 'iee-assets/area-animation-pack/'
DIST = RELEASE / 'dist-local/0.1.0-beta.2'
WORK = ROOT / 'build/beta2-r6'
CATALOG_SHA = '886F2F622AD6A0C8E09020977EB6709D42D5AA0ED1C06C501EC078500DC72032'
EFFECT_BATCH = ROOT / 'effects/batches/spstones-bezier-20261212-v1'
GAME = get_path('bg2ee_game_root')


def load(path):
    return json.loads(path.read_bytes())


def pin(path, digest, size=None):
    require(path.is_file() and (size is None or path.stat().st_size == size)
            and sha(path) == digest.upper(), f'Unexpected input: {path}')
    return path


def source_name(path):
    return (path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT)
            else 'config://bg2ee_game_root/' + path.relative_to(GAME).as_posix())


class Projection:
    def __init__(self, base, metadata):
        self.base, self.metadata = base, metadata
        self.files = {}
        self.removed = set()
        self.content = self.read_json(CONTENT)
        self.runtime = self.read_json(RUNTIME)
        self.blocks = re.split(r'(?m)(?=^BEGIN )', self.read(TP2).decode('utf-8-sig').replace('\r\n', '\n'))
        self.components = self.read_json(COMPONENTS)
        self.blocks_by_component = {int(m[1]): i for i, block in enumerate(self.blocks)
                                    if (m := re.search(r'(?m)^  DESIGNATED (\d+)$', block))}
        self.copy_members = {(component, dest.lower()): member
                             for component, i in self.blocks_by_component.items()
                             for member, dest in COPY.findall(self.blocks[i])}
        self.actions = {}
        self.rows = {(row['component_id'], row['destination'].lower()): row for row in self.content['entries']}
        self.original = checksums(base)

    def read(self, member):
        return self.metadata[member] if member in self.metadata else self.base.read(member)

    def read_json(self, member):
        return json.loads(self.read(member))

    def add_actions(self, component, *lines):
        self.actions.setdefault(component, []).extend('  ' + line for line in lines)

    def replace_actions(self, component, transform):
        i = self.blocks_by_component[component]
        self.blocks[i] = transform(self.blocks[i])

    def row(self, component, destination):
        return self.rows[(component, destination.lower())]

    def project_file(self, component, destination, path, digest=None, *, template=None):
        key = component, destination.lower()
        row = self.rows.get(key)
        if row is None:
            row = dict(template, component_id=component, install_order=component, destination=destination)
            self.rows[key] = row
            member = f"bg2hd/payload/{row['payload_group']}/{Path(destination).name}"
            self.add_actions(component, f'COPY_LARGE ~{member}~ ~{destination}~')
        else:
            member = self.copy_members[key]
        digest = digest or sha(path)
        row.update(source=source_name(path), source_run=source_name(path.parent),
                   bytes=path.stat().st_size, sha256=digest)
        if self.original.get(member) != digest:
            self.files[member] = path, digest
        return row

    def refresh(self, component, *destinations):
        refresh = self.runtime['renderer']['startup_loading']['refresh_components']
        entry = next((entry for entry in refresh if entry['component_id'] == component), None)
        if entry is None:
            entry = dict(component_id=component, files={})
            refresh.append(entry)
        entry['files'].update({dest: self.row(component, dest)['sha256'] for dest in destinations})

    def finish(self, build):
        rows = list(self.rows.values())
        self.content['entries'] = rows
        self.metadata[CONTENT] = json_bytes(self.content)
        self.metadata[RUNTIME] = json_bytes(self.runtime)
        self.metadata[COMPONENTS] = json_bytes(self.components)
        for component, actions in self.actions.items():
            i = self.blocks_by_component[component]
            self.blocks[i] = self.blocks[i].rstrip() + '\n' + '\n'.join(actions) + '\n\n'
        self.metadata[TP2] = ''.join(self.blocks).encode()
        optimization = self.read_json(OPTIMIZATION)
        destinations, kinds = installed_sizes(rows)
        totals = dict(destinations=destinations, by_kind=kinds, content_bytes=sum(kinds.values()))
        optimization['installed'].update(totals)
        build['installed_payload'].update(totals)
        build['archive_payload_files'] = sum(name.startswith('bg2hd/payload/') for name in
                                             (set(self.original) | self.metadata.keys() | self.files.keys()) - self.removed)
        build.update(content_entries=len(rows), content_manifest_sha256=sha_bytes(self.metadata[CONTENT]))
        self.metadata[OPTIMIZATION] = json_bytes(optimization)


def project_sprites(projection):
    prefix = 'iee-assets/creature-sprites/'
    catalog = ROOT / 'output/characters-xbr-gpu-q3m-cpu-20261207-v1/catalogue-test/CreatureSprites-XN.catalog'
    parsed = read_sealed_catalog_index(catalog, CATALOG_SHA)
    require(len(parsed['animations']) == 331, 'Unexpected xBR animation count')
    shards = {item['registry'].lower(): item for item in parsed['shards']}
    catalog_dest = prefix + catalog.name
    template = projection.row(4200, catalog_dest)
    group = template['payload_group']
    removed = {key[1] for key in projection.rows if key[0] == 4200 and key[1].startswith(prefix)
               and key[1] not in shards and key[1] != catalog_dest.lower()}
    for dest in removed:
        del projection.rows[4200, dest]
    def strip_old(block):
        for source, dest in COPY.findall(block):
            if dest.lower() in removed:
                projection.removed.add(source)
        return '\n'.join(line for line in block.split('\n')
                         if not (match := COPY.fullmatch(line)) or match[2].lower() not in removed)
    projection.replace_actions(4200, strip_old)
    projection.project_file(4200, catalog_dest, catalog, CATALOG_SHA)
    for i, shard in enumerate(shards.values(), 1):
        dest, digest = shard['registry'], shard['sha256']
        path = GAME / dest
        member = f'bg2hd/payload/{group}/{path.name}'
        if projection.original.get(member) != digest:
            pin(path, digest, shard['registry_bytes'])
        projection.project_file(4200, dest, path, digest, template=template)
        if i % 4000 == 0:
            print(f'xBR: {i}/{len(shards)} shards qualified', flush=True)
    projection.runtime['renderer']['creature_sprite_runtime'].update(
        catalog_sha256=CATALOG_SHA, compact_shards=len(shards),
        sampling='BOX', model='xBR x2; Character xBR + Q3M K6')
    projection.runtime['renderer']['creature_sprite_runtime'].pop('ankheg_nearest_contours', None)
    projection.runtime['owned_ini_keys']['sprites-approved-creatures-x2']['Shaders'].update(
        CreatureSpriteFilter='Box', CreatureSpriteFilterFollowGame='false')
    for row in projection.rows.values():
        if row['component_id'] == 4200:
            row['model'] = 'xBR x2 with Character Q3M K6'
    next(row for row in projection.components['components'] if row['id'] == 4200).update(
        name='Creature sprites (xBR x2, Box, 331 animations)')
    projection.refresh(4200, catalog_dest)


def group_area(projection, component, area, expected_registry=None):
    directory = GAME / 'iee-assets/areas' / area
    registry = (directory / REGISTRY).read_bytes()
    if expected_registry:
        require(sha_bytes(registry) == expected_registry, f'{area} registry differs from validation')
    manifest = load(directory / 'manifest.json')
    frames = [frame for resource in manifest['resources'] for frame in resource['frames']]
    require(len(frames) == manifest['frame_count'], f'{area} frame inventory differs')
    manifest['registry_version'], = struct.unpack_from('<I', registry, 8)
    manifest['registry_sha256'] = sha_bytes(registry).lower()
    manifest['registry_bytes'] = len(registry)
    header = struct.Struct('<8sQII')
    row_struct = struct.Struct('<6IQQ4I')
    data_start = header.size + row_struct.size * len(frames)
    table, data = bytearray(), bytearray()
    for frame in frames:
        raw = (directory / frame['asset']).read_bytes()
        w, h = frame['logical_size_x1']
        scale = next((s for s in (2, 4) if w*h*s*s*4 == len(raw)), None)
        require(scale == 2, f'{area}/{frame["asset"]} is not x2')
        frame.pop('physical_size_x4', None)
        frame.update(physical_size_x2=[w*scale, h*scale], bytes=len(raw), sha256=sha_bytes(raw).lower())
        table.extend(row_struct.pack(w*scale, h*scale, 0, 0, w*scale, h*scale,
                                     data_start+len(data), 0, len(raw), zlib.crc32(raw), 0, 0))
        data.extend(raw)
    manifest.update(scale=2, raw_bytes=len(data))
    group = area + '.grouped'
    blob = header.pack(b'AAX4GRP1', data_start + len(data), zlib.crc32(registry), len(frames)) + table + data
    require(len(blob) <= 128 << 20, f'{area} exceeds the grouped archive budget')
    destinations = [f'iee-assets/areas/{area}/{REGISTRY}', f'iee-assets/areas/{area}/manifest.json', AREA_PACK + group]
    out = WORK / area
    out.mkdir(exist_ok=True)
    template = projection.row(component, destinations[0])
    for destination, raw in zip(destinations, (registry, json_bytes(manifest), blob)):
        path = out / Path(destination).name
        path.write_bytes(raw)
        projection.project_file(component, destination, path, template=template)
    projection.refresh(component, *destinations)


def project_effects(projection):
    scope, contract = load(EFFECT_BATCH / 'release-scope.json'), load(EFFECT_BATCH / 'contract.json')
    verifier = runpy.run_path(str(EFFECT_BATCH / 'verify_projection.py'))
    with ExitStack() as stack:
        parent = verifier['Package'](Path(projection.base.filename), stack)
        dev = verifier['Package'](GAME, stack)
        verifier['verify'](parent, dev, scope, contract)
        for a, b in zip(verifier['catalogue'](parent), verifier['catalogue'](dev)):
            require({key: value for key, value in a.items() if key != 'SPSTONES'} ==
                    {key: value for key, value in b.items() if key != 'SPSTONES'}, 'Unapproved effect metadata changes')
    destinations = []
    for row in projection.content['entries']:
        dest = row['destination']
        if not dest.startswith('iee-assets/effects/') or row['component_id'] != 4100:
            continue
        name = Path(dest).name
        path = GAME / dest
        digest = sha(path)
        if digest != row['sha256']:
            expected = scope['steam_dev_pack'][name]
            require((digest, path.stat().st_size) == (expected['sha256'], expected['bytes']),
                    f'Effect pack change differs from the restoration receipt: {name}')
            projection.project_file(4100, dest, path, digest)
        if name.endswith(('.index', '.registry', '.json')):
            destinations.append(dest)
    bam = 'override/SPSTONES.bam'
    projection.project_file(4100, bam, pin(GAME / bam, contract['carrier_sha256']), contract['carrier_sha256'])
    projection.refresh(4100, bam, *destinations)


def project_maps(projection):
    maps = RELEASE / 'manifests'
    bridge = load(maps / 'ar1300-bridge-release-candidate-v2.json')
    projection.add_actions(1360, 'MKDIR ~iee-assets/bridge-transition~')
    media = {}
    for name, item in bridge['media'].items():
        path = pin(ROOT / item['path'], item['sha256'], item['bytes'])
        dest = f'iee-assets/bridge-transition/{name}'
        row = projection.project_file(1200, dest, path, item['sha256'])
        projection.project_file(1360, dest, path, item['sha256'], template=dict(
            row, component_label='map-ar1304', payload_group='map-ar1304', replaces_component_output=True))
        media[name] = item['sha256']
    bridge_runtime = projection.runtime['renderer']['ar1300_bridge']
    bridge_runtime.update(media_sha256=media, matte_sha256=media['BRIDGE01-pregraded-2048.alpha'],
                          shared_components=[1200, 1360])
    night = load(maps / 'ar2800-gate02-night-release-candidate.json')
    dest = 'iee-assets/bridge-transition/AR2800/night-ratio.bgra'
    item = night['added_media'][dest]
    projection.project_file(2840, dest, pin(ROOT / item['source'], item['sha256'], item['bytes']), item['sha256'],
                            template=projection.row(2840, dest.replace('night-ratio.bgra', 'closed.bgra')))
    projection.refresh(2840, dest)
    jet = load(maps / 'ilmater-jet-release-candidate.json')
    for dest, item in jet['media'].items():
        path = pin(ROOT / item['path'], item['sha256'], item['bytes'])
        for component, area in [(1060, 'AR0703'), (1100, 'AR0408')]:
            projection.add_actions(component, 'MKDIR ~iee-assets/bridge-transition/ILMATER~')
            projection.project_file(component, dest, path, item['sha256'], template=dict(
                projection.row(component, f'override/{area}.WED'), replaces_component_output=component == 1100))
            projection.refresh(component, dest)
    for component, area in [(1200, 'AR1300'), (1360, 'AR1304'), (1060, 'AR0703'), (1100, 'AR0408')]:
        if area != 'AR1300':
            cmd = 'powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File bg2hd/tools/bg2hd-map-events.ps1'
            projection.add_actions(component, f'AT_NOW map_event_result ~{cmd} -Action Apply -Area {area}~',
                                   'ACTION_IF map_event_result != 0 THEN BEGIN FAIL @19 END',
                                   f'AT_UNINSTALL ~{cmd} -Action Restore -Area {area}~')
        if area in ('AR1300', 'AR1304'):
            projection.refresh(component, *(f'iee-assets/bridge-transition/{name}' for name in media))
    shader = 'override/fpSEAM.glsl'
    path = pin(GAME / shader, jet['runtime']['shader_sha256'])
    bundle = projection.read_json(BUNDLE)
    file = next(row for row in bundle['files'] if row['path'] == shader)
    file.update(bytes=path.stat().st_size, sha256=jet['runtime']['shader_sha256'])
    projection.metadata[BUNDLE] = json_bytes(bundle)
    projection.metadata['bg2hd/renderer/' + shader] = path.read_bytes()

    group_area(projection, 3008, 'AR0309', 'EB8736A969BE709B86DB9284B4C5FD324626338C0369CE89AA265BB35700FAF0')
    group_area(projection, 3039, 'AR2300')
    page = 'override/A230077.PVRZ'
    digest = load(ROOT / 'maps/AR2300/runs/fall2-secondary-pvrz-ab-20261208-v1/delta.json')['candidate_sha256'].upper()
    projection.project_file(3760, page, pin(GAME / page, digest), digest)
    projection.refresh(3760, page)
    carrier = 'override/FALL2.BAM'
    digest = '4602BB8B84ABE0FB01FD6ED3A6CA7836175E0CC780F6B789FC8E96E800847A3B'
    projection.add_actions(3039, 'MKDIR ~override~')
    projection.project_file(3039, carrier, pin(GAME / carrier, digest), digest,
                            template=projection.row(3039, AREA_PACK + 'AR2300.index'))
    projection.refresh(3039, carrier)

    area = 'OH7300'
    registry = f'iee-assets/areas/{area}/{REGISTRY}'
    index = AREA_PACK + area + '.index'
    template = projection.row(3038, registry)
    projection.add_actions(3038, 'MKDIR ~override~')
    for dest in (registry, index, 'override/OH7300.ARE', 'override/OH73NECR.bam'):
        projection.project_file(3038, dest, GAME / dest, template=template)
        projection.refresh(3038, dest)
    original_registry = projection.base.read(projection.copy_members[3038, registry.lower()])
    updated_registry = (GAME / registry).read_bytes()
    require(original_registry.count(b'OHHNECR\0') == 1 and
            original_registry.replace(b'OHHNECR\0', b'OH73NECR') == updated_registry,
            'OH7300 registry has unexpected changes outside the fog alias')
    index_before = projection.base.read(projection.copy_members[3038, index.lower()])
    index_expected = index_before[:16] + struct.pack('<I', zlib.crc32(updated_registry)) + index_before[20:]
    require(index_expected == (GAME / index).read_bytes(), 'OH7300 index has changes outside the registry binding')
    manifest_dest = f'iee-assets/areas/{area}/manifest.json'
    manifest = projection.read_json(projection.copy_members[3038, manifest_dest.lower()])
    manifest_text = json_bytes(manifest).replace(b'OHHNECR', b'OH73NECR')
    manifest = json.loads(manifest_text)
    manifest['registry_sha256'] = sha_bytes(updated_registry).lower()
    manifest_out = WORK / 'OH7300' / 'manifest.json'
    manifest_out.parent.mkdir(exist_ok=True)
    manifest_out.write_bytes(json_bytes(manifest))
    projection.project_file(3038, manifest_dest, manifest_out)

    area_map_component, = [c['id'] for c in projection.components['components'] if c['label'] == 'map-ar0413']
    projection.runtime['renderer']['startup_loading']['refresh_components'].append({
        'component_id': 6000, 'only_if_installed': area_map_component, 'files': {
            'override/ZV0413.TIS': '51CA70FCD0EA2ACDEC01FEC486457F707155FB35FC0D3A5D1D883CB386C94EE6',
        },
    })


def project_combined_renderer(base, build, metadata, renderer_path, *, water_contract=None):
    renderer = renderer_path.read_bytes()
    require(b'PVR libdeflate enabled at the native Demand decode boundary' in renderer and
            b'SetCursor\0' in renderer and b'AR2806 parasites world lighting' in renderer,
            'The final renderer must include libdeflate, the beta cursor, and the night-lighting fixes')
    project_renderer(base, build, metadata, renderer, build['version'], build['revision'],
                     water_contract=water_contract)
    runtime = json.loads(metadata[RUNTIME])
    runtime['beta_reporter']['core_files'][Path(DLL).name] = build['renderer_dll_sha256']
    metadata[RUNTIME] = json_bytes(runtime)


def write_archive(base, partial, expected, metadata, files):
    metadata[CHECKS] = ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())).encode('ascii')
    with ThreadPoolExecutor(max_workers=8) as executor, ZipFile(partial, 'x') as out:
        for i, name in enumerate(sorted(set(expected) | {CHECKS}), 1):
            if name in metadata:
                info = ZipInfo(name, ZIP_EPOCH)
                info.external_attr = 0o644 << 16
                out.writestr(info, metadata[name], compress_type=ZIP_DEFLATED, compresslevel=4)
            elif name in files:
                path, digest = files[name]
                write_changed(out, name, path, digest, executor)
            else:
                transfer_entry(base, out, base.getinfo(name), fixed_timestamp=True)
            if i % 2000 == 0:
                print(f'{i}/{len(expected)+1} members written', flush=True)


def package(plan_only, renderer_path, projected):
    parent = load(RELEASE / 'manifests/local-archive-beta.2-r5.json')
    source = ROOT / parent['archive']['path']
    require(source.stat().st_size == parent['archive']['bytes'], 'Unexpected r5 ZIP size')
    output = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r6.zip'
    partial = output.with_suffix('.partial.zip')
    sidecar = output.with_suffix('.zip.sha256')
    record_path = RELEASE / 'manifests/local-archive-beta.2-r6.json'
    WORK.mkdir(exist_ok=True)
    if not plan_only:
        require(not any(p.exists() for p in (output, partial, sidecar, record_path)), 'Choose a new revision')
        if projected is None:
            pin(source, parent['archive']['sha256'])
    with ZipFile(projected or source) as base:
        build = json.loads(base.read(BUILD))
        require((build['version'], build['revision'], build['package_kind']) ==
                ('0.1.0-beta.2', 'r6' if projected else 'r5', 'local-open-beta'), 'Unexpected parent beta')
        if projected:
            require(build['source_archive_sha256'] == parent['archive']['sha256'],
                    'The projected archive does not derive from r5')
        build.update(revision='r6', source_archive_sha256=parent['archive']['sha256'], validated_in_game=False)
        metadata = {}
        project_combined_renderer(base, build, metadata, renderer_path)
        if projected:
            verify_ar2804_waterfall_archive(base)
            runtime = json.loads(metadata[RUNTIME])
            require(runtime['renderer']['creature_sprite_runtime']['catalog_sha256'] == CATALOG_SHA,
                    'The projected archive has an unexpected sprite catalogue')
            expected = checksums(base)
            metadata[BUILD] = json_bytes(build)
            expected.update({name: sha_bytes(data) for name, data in metadata.items()})
            verify_water_projection(base, metadata, expected)
            if not plan_only:
                write_archive(base, partial, expected, metadata, {})
        else:
            expected = project_payload(base, build, metadata, plan_only, partial)
    if plan_only:
        return
    with ZipFile(partial) as archive:
        verify_headers(archive, expected)
        verify_ar2804_waterfall_archive(archive)
    subprocess.run([sys.executable, str(EFFECT_BATCH / 'verify_projection.py'), str(source), str(partial)], check=True)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(parent, revision='r6', parent={'revision': 'r5', 'sha256': parent['archive']['sha256']},
                  renderer_sha256=build['renderer_dll_sha256'], beta_reporter=build['beta_reporter'],
                  builder='tools/prepare_beta2_r6.py --renderer build/beta2-r6/renderer/InfinityEngine-Enhancer.dll')
    record['archive'] = dict(path=output.relative_to(ROOT).as_posix(), sha256=digest, bytes=partial.stat().st_size,
                             members=len(expected)+1, content_entries=build['content_entries'])
    record['qualification'] = dict(packaged_payload='Phase6B and all ZIP member SHA-256 verified',
                                   packaged_steam_lifecycle='pending', public_distribution='blocked')
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as file:
        file.write(f'{digest}  {output.name}\n')
    with record_path.open('xb') as file:
        file.write(json_bytes(record))
    print(f'{output.name}: {digest}', flush=True)


def project_payload(base, build, metadata, plan_only, partial):
    get_path('bg2ee_game_root', required=True)
    project_ar2804_waterfall(base, build, metadata)
    projection = Projection(base, metadata)
    project_maps(projection)
    print('Map inputs assembled', flush=True)
    project_effects(projection)
    project_sprites(projection)
    bundle = projection.read_json(BUNDLE)
    size = sum(file['bytes'] for file in bundle['files'])
    optimization = projection.read_json(OPTIMIZATION)
    optimization['installed']['renderer_manifest_bytes'] = size
    metadata[OPTIMIZATION] = json_bytes(optimization)
    build['installed_payload']['renderer_manifest_bytes'] = size
    for name in ('BG2HDMapOpening.cs', 'bg2hd-map-events.ps1', 'Install-BG2HD.ps1'):
        member = 'bg2hd/tools/' + name
        metadata[member] = (RELEASE / member).read_bytes()
    for member in base.namelist():
        if member.startswith('bg2hd/tra/') and member.endswith('/setup.tra'):
            original = base.read(member)
            updated, count = re.subn(rb'(?m)^(@104200[^\r\n]*?)\(Q3m x2\)', rb'\1(xBR x2)', original)
            require(count == 1, f'Sprite label missing: {member}')
            metadata[member] = updated
    projection.finish(build)
    metadata[BUILD] = json_bytes(build)
    metadata['BUILD-STATUS.txt'] = b'BG2 HD Visual Project 0.1.0-beta.2 r6\nBETA LOCALE. Steam lifecycle pending.\n'
    header, history = base.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (header + '\n\n## 0.1.0-beta.2 r6\n\n'
        '- Sprites monde xBR x2, filtre Box.\n'
        '- Report a Bug : curseur main Windows au survol.\n'
        '- Intègre les correctifs de cartes et le contour validé de Peau de pierre.\n\n' + history.lstrip('\n')).encode()
    expected = {name: digest for name, digest in projection.original.items() if name not in projection.removed}
    expected.update({name: digest for name, (_, digest) in projection.files.items()})
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    verify_water_projection(base, metadata, expected)
    print(f'{len(expected) + 1} members; {len(projection.files)} projected file inputs; {len(projection.removed)} removed', flush=True)
    if not plan_only:
        write_archive(base, partial, expected, metadata, projection.files)
    return expected


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--renderer', type=Path, default=WORK / 'renderer/InfinityEngine-Enhancer.dll')
    parser.add_argument('--projected', type=Path, help='Reuse the payload of an already projected r6 before finalization')
    args = parser.parse_args()
    package(args.plan, args.renderer, args.projected)
