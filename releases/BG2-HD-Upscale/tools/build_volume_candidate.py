"""Project the validated volume optimizations over the verified alpha.14 ZIP."""
from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from copy import copy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

from build_complete_candidate import (BUILD, CHECKS, DIST, DLL, MOD, RELEASE, ROOT, TP2,
                                      checksums, json_bytes, read, relative, require, sha)
from compress_optimized_candidate import CHUNK, ParallelDeflate, WORKERS
from workspace_paths import get_path

PREVIOUS = '0.1.0-alpha.14'
VERSION = '0.1.0-alpha.15'
BASE = DIST / 'alpha14-complete-20261122-v2' / f'BG2HD-{PREVIOUS}-windows-local-alpha-deflate.zip'
DLL_SOURCE = ROOT / 'engine/InfinityEngine-Enhancer/source-patchee/build-sprite-registry-v10-nearest-20261122-v1/Release' / Path(DLL).name
MAP_RUN = ROOT / 'pipeline/recipes/map-rdo-t32-20261122-v1/run'
AREA_RUN = ROOT / 'pipeline/recipes/area-animation-x2-20261122-v1/run'
EFFECT_RUN = ROOT / 'effects/research/rgba-x2-20261122-v1/run/v2/final'
SPRITE_RUN = ROOT / 'sprite/.work/registry-v10-20261122-v1/dev-install'
OPTIMIZATION = 'optimization-release.json'
COPY = re.compile(r'(?m)^  COPY_LARGE ~([^~]+)~ ~([^~]+)~$')
ZIP_EPOCH = (1980, 1, 1, 0, 0, 0)


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest().upper()


def find_copy_sections(tp2):
    return re.split(r'(?m)(?=^BEGIN )', tp2)


def installed_sizes(rows):
    destinations = {}
    for row in sorted(rows, key=lambda x: (x['install_order'], x['component_id'])):
        dest = row['destination'].lower()
        require(dest not in destinations or row.get('replaces_component_output'), f'Unexpected duplicate {dest}')
        destinations[dest] = row
    result = Counter()
    for row in destinations.values():
        result[row['kind']] += row['bytes']
    return len(destinations), dict(sorted(result.items()))


def project(base, expected, base_sha):
    active = read(RELEASE / 'manifests/release.json')['version']
    require(active in (PREVIOUS, VERSION), f'Unexpected working release: {active}')
    def manifest(name):
        member = MOD + name + '.json'
        data = base.read(member)
        if active == PREVIOUS:
            require((RELEASE / 'manifests' / (name + '.json')).read_bytes() == data,
                    f'Working {name} has changes beyond alpha.14')
        return json.loads(data)

    content, release, renderer, runtime, layout, reconciliation = (
        manifest(name) for name in ('content', 'release', 'renderer-bundle', 'runtime-compatibility',
                                    'payload-layout', 'release-reconciliation'))
    components = manifest('components')
    require(release['version'] == PREVIOUS, 'Unexpected parent release')
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    if active == PREVIOUS:
        require((RELEASE / TP2).read_text(encoding='utf-8-sig') == tp2, 'Working TP2 differs from alpha.14')
    rows = content['entries']
    baseline = installed_sizes(rows)
    target_rows = {(row['component_id'], row['destination'].lower()): row for row in rows}
    require(len(target_rows) == len(rows), 'Ambiguous installed pathname in component')
    area_components = {row['component_id'] for row in rows if row['kind'] == 'area-animation'}
    game = Path(get_path('bg2ee_game_root', required=True))
    receipts = game / 'iee-qa-backups'
    maps = read(receipts / 'optim-rdo-t32-all-maps-20261122-v1/receipt.json')
    map_files = {name.lower(): row for name, row in maps['files'].items()}
    areas = read(receipts / 'optim-area-registry-v4-20261122-v1/receipt.json')
    effects = read(receipts / 'optim-effects-x2-20261122-v2/receipt.json')
    sprites = read(SPRITE_RUN / 'receipt.json')
    sprite_files = {row['old'].lower(): row for row in sprites['files']}
    revision = read(receipts / 'optim-sprite-registry-v10-20261122-v1/ankheg-nearest.json')
    dll_sha = sha(DLL_SOURCE)
    require(dll_sha == revision['dll_after'], 'Unexpected renderer SHA-256')
    marker = runtime['renderer']['map_water_runtime']['build_contract']
    dll_data = DLL_SOURCE.read_bytes()
    require(all(x.encode() in dll_data or x.encode('utf-16le') in dll_data for x in (
        marker, 'EffectSharedTiles-X4.bin', 'AreaAnimations-X4.zip', 'IEECSZN',
        'EnableEffectTextureLinearFiltering', 'EnableGroundItemIconX2', 'EnableItemDescriptionX4')),
        'Renderer lacks a required capability')

    files = {DLL: (DLL_SOURCE, dll_sha)}
    old_members, unchanged_copy, old_sprites = set(), set(), set()
    map_pages, changed_maps = {}, set()
    count = Counter()

    def replace_asset(row, path, digest, member=None, new_destination=None):
        require(path.is_file() and len(digest) == 64, f'Missing release source: {path}')
        if member is None:
            member = f'bg2hd/payload/{row["payload_group"]}/{path.name}'
        record = (path, digest)
        if member in files:
            require(files[member][1] == digest, f'Conflicting replacement: {member}')
        else:
            files[member] = record
        row.update(source=relative(path), source_run=relative(path.parent), bytes=path.stat().st_size, sha256=digest)
        if new_destination:
            row['destination'] = new_destination
        return member

    def replace_copy(component, match):
        old, dest = match.groups()
        row = target_rows.get((component, dest.lower()))
        if row is None:
            unchanged_copy.add(old)
            return match.group()
        name = Path(dest).name
        new = None
        if row['kind'] == 'map' and dest.lower().endswith('.pvrz'):
            selected = map_files.get(dest.lower())
            before = row['sha256']
            require(selected is not None and before == selected['orig'], f'RDO receipt differs: {dest}')
            after = selected['new']
            if before != after:
                path = MAP_RUN / 'pages' / f'{before}.PVRZ'
                archive_path = f'bg2hd/payload/map-shared-pages/{after}.PVRZ'
                new = replace_asset(row, path, after, archive_path)
                map_pages[before] = after
                changed_maps.add(dest.lower())
                layout['map_copy_sources'][f'{component}/{dest}'] = new
                row['model'] += '+PVRZ-RDO-T32'
                count['map_rows'] += 1
        elif row['kind'] == 'area-animation' and name in ('AreaAnimations-X4.zip', 'AreaAnimations-X4.registry'):
            if Path(dest).suffix == '.zip':
                path, digest = AREA_RUN / 'area-animation-pack' / name, areas['zip_new']
            else:
                zone = row['area']
                path, digest = AREA_RUN / 'areas' / zone / name, areas['zones'][zone]['registry_after']
            new = replace_asset(row, path, digest)
            row.update(scale=2, model='AreaAnimationArchive-X2' if name.endswith('.zip') else 'AreaAnimationRuntimeV4')
            count['areas'] += 1
        elif row['kind'] == 'area-animation' and dest.startswith('iee-assets/area-animation-pack/') and name.endswith('.index'):
            path = AREA_RUN / 'area-animation-pack' / name
            new = replace_asset(row, path, sha(path))
            row.update(scale=2, model='AreaAnimationArchiveSeekIndex-X2')
            count['areas'] += 1
        elif dest.startswith('iee-assets/effects/') and (name in effects['new'] or name == 'manifest.json'):
            path = EFFECT_RUN / name
            new = replace_asset(row, path, effects['new'][name] if name in effects['new'] else sha(path))
            row.update(model='EffectAnimationRuntimeV4MixedScaleSharedTiles', qa_status='pending-ingame')
            count['effects'] += 1
        elif row['kind'] == 'sprite' and name.lower() in sprite_files:
            item = sprite_files[name.lower()]
            require(row['sha256'] == item['before'], f'Sprite original differs: {dest}')
            old_sprites.add(old)
            dest = str(Path(dest).with_name(item['new'])).replace('\\', '/')
            new = replace_asset(row, SPRITE_RUN / item['new'], item['after'], new_destination=dest)
            row['model'] = 'Q3m-x2-Nearest-CompactV10'
            count['sprites'] += 1
        elif row['kind'] == 'sprite' and name == 'CreatureSprites-XN.catalog':
            require(row['sha256'] == sprites['catalog_before'], 'Wrong parent sprite catalog')
            new = replace_asset(row, SPRITE_RUN / name, sprites['catalog_after'])
            row['model'] = 'Q3m-x2-Nearest-MixedCompactV10'
            count['sprites'] += 1
        if new is None:
            unchanged_copy.add(old)
            return match.group()
        old_members.add(old)
        return f'  COPY_LARGE ~{new}~ ~{dest}~'

    sections = []
    for section in find_copy_sections(tp2):
        component = re.search(r'(?m)^  DESIGNATED (\d+)$', section)
        if component:
            identifier = int(component[1])
            section = COPY.sub(lambda match: replace_copy(identifier, match), section)
            if identifier in area_components:
                section = re.sub(r'\(x4\)~', '(x2)~', section, count=1)
            if identifier == 4100:
                section = section.replace('Effect animations (x4)', 'Effect animations (mixed x2/x4)')
        sections.append(section)
    tp2 = re.sub(r'(?m)^VERSION ~[^~]+~$', f'VERSION ~{VERSION}~', ''.join(sections), count=1)
    require(count['areas'] == 469 and count['effects'] == 8 and count['sprites'] == 40 and len(old_sprites) == 39,
            f'Incomplete transformation: {count}')
    require(changed_maps == {name for name, item in map_files.items() if item['orig'] != item['new']},
            'Incomplete RDO coverage')
    transport = 'bg2hd/transport/4200.tsv'
    transport_rows = base.read(transport).decode('utf-8-sig').splitlines()
    kept = [line for line in transport_rows if line.split()[1] not in old_sprites]
    require(len(transport_rows) - len(kept) == 39, 'Wrong number of replaced compact sprites')
    removed = (old_members - unchanged_copy - files.keys()) | {name + '.compact' for name in old_sprites}
    removed -= old_sprites  # Only their .compact payloads exist in alpha.14.
    transport_updates = {}
    all_planes, required_planes = set(), set()
    for identifier, member in list(layout['restoration_lists'].items()):
        if member == transport:
            continue
        lines = base.read(member).decode('utf-8-sig').splitlines()
        remaining = []
        for line in lines:
            fields = line.split()
            require(len(fields) == 7 and fields[0] == 'P', f'Unexpected map transport row: {member}')
            planes = set(fields[4:6])
            all_planes.update(planes)
            if fields[1] in removed and fields[1] not in expected:
                removed.discard(fields[1])
            if fields[1] in old_members and fields[1] not in unchanged_copy:
                continue
            remaining.append(line)
            required_planes.update(planes)
        if not remaining:
            removed.add(member)
            del layout['restoration_lists'][identifier]
            pattern = (rf'(?m)^  AT_NOW expand_payload_result ~[^\n]* {identifier}~\n'
                       r'^  ACTION_IF expand_payload_result != 0 THEN BEGIN FAIL [^\n]*\n')
            tp2, actions = re.subn(pattern, '', tp2)
            require(actions == 1, f'Missing map transport action: {identifier}')
        elif remaining != lines:
            transport_updates[member] = ('\n'.join(remaining) + '\n').encode()
    removed |= all_planes - required_planes
    require(removed <= expected.keys(), f'Unexpected missing members: {sorted(removed - expected.keys())[:5]}')

    optimization = dict(version=VERSION, parent_version=PREVIOUS, parent_zip_sha256=base_sha,
        renderer_sha256=dll_sha, changed_rows=dict(count),
        maps=dict(changed_destinations=len(changed_maps), unique_inputs=len(map_pages), recipe=relative(MAP_RUN.parent),
                  ingame='development accepted RDO T=32'),
        areas=dict(zones=234, scale=2, registry_version=4, recipe=relative(AREA_RUN.parent),
                   ingame='development accepted'),
        effects=dict(x2_resources=631, x4_resources=102, registry_version=4, sampler='LINEAR',
                     recipe=relative(EFFECT_RUN), ingame='XIPLAUIN in AR3000 passed; broader coverage pending'),
        sprites=dict(compact_registries=39, routes=154, families=['CHFB1', 'MOGH', 'MAKH'], sampler='NEAREST',
                     recipe='sprite/research/registry-v10', ingame='three families accepted in development'),
        qa_scope='development tests plus packaging verification; clean game visual QA pending')

    blocks, files, removed, optimization = finish_projection(
        base, base_sha, content, release, renderer, runtime, layout, reconciliation,
        components, optimization, dll_sha, baseline, tp2, transport, kept, files, removed)
    blocks.update(transport_updates)
    return blocks, files, removed, optimization


def finish_projection(base, base_sha, content, release, renderer, runtime, layout, reconciliation,
                      components, optimization, dll_sha, baseline, tp2, transport, kept, files, removed):
    renderer_size = DLL_SOURCE.stat().st_size
    dll_record = next(row for row in renderer['files'] if row['path'] == Path(DLL).name)
    original_renderer_bytes = dll_record['bytes']
    original_renderer_sha = dll_record['sha256']
    dll_record.update(bytes=renderer_size, sha256=dll_sha)
    source_tree = 'workspace:engine/InfinityEngine-Enhancer/source-patchee'
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    renderer.update(bundle_id=f'iee-{VERSION}', source_tree=source_tree)
    renderer['build_environment']['command'] = f'cmake --build {relative(DLL_SOURCE.parents[1])} --config Release --target InfinityEngine-Enhancer'
    binding = runtime['renderer']
    binding['active_development_install'].update(bytes=renderer_size, sha256=dll_sha, qa_evidence=f'manifests/{OPTIMIZATION}')
    binding['reproducible_source_build'].update(source=source_tree, output_bytes=renderer_size, output_sha256=dll_sha,
        build_status='Local build; see optimization-release.json for source fingerprints and scoped QA.')
    binding['area_animation_runtime'].update(registry_version=4, supported_registry_versions=[1, 2, 3, 4], stored_scale=2)
    binding['effect_animation_runtime'].update(registry_version=4, supported_registry_versions=[1, 2, 3, 4],
        sampling='LINEAR', storage_index='IEETSHR1; 631 resources stored at x2, 102 at x4.',
        optimized_scope='XIPLAUIN confirmed in AR3000; broader visual coverage pending.')
    binding['creature_sprite_runtime'] = dict(catalog_version=2, compact_format='IEECSZN V10',
        compact_shards=39, sampling='NEAREST', ankheg_nearest_contours='Q3m pixels; CatmullRom retains SDF mode')
    runtime['owned_ini_keys']['core-steam']['Shaders']['EnableEffectTextureLinearFiltering'] = 'true'
    reconciliation['renderer'].update(base_sha256=original_renderer_sha,
        sha256=dll_sha, source=relative(DLL_SOURCE), source_tree=source_tree)
    reconciliation['volume_optimization'] = f'manifests/{OPTIMIZATION}'
    reconciliation['effects'].update(decision='replace-runtime-storage-with-v4-mixed-x2-x4',
                                    runtime_scope=optimization['effects']['ingame'])
    reconciliation_bytes = json_bytes(reconciliation)
    water = binding['map_water_runtime']
    water.update(dll_sha256=dll_sha, evidence=dict(path='releases/BG2-HD-Upscale/manifests/release-reconciliation.json',
                 bytes=len(reconciliation_bytes), sha256=sha_bytes(reconciliation_bytes)))
    release['version'] = VERSION
    release['manifest_files'].append(f'manifests/{OPTIMIZATION}')
    release['blocking_conditions'].append('optimized-v4-effects-broader-ingame-coverage-pending')
    release['content_scope']['maps'] += ' Pages PVRZ RDO T=32, géométrie x4 conservée.'
    release['content_scope']['animations'] = '234 zones, registres V4 et archive tuilée partagée en x2 réel.'
    release['content_scope']['effects'] = ('733 ressources et porteurs natifs. Registre V4, IEETSHR1, 631 ressources x2 '
                                           'et 102 x4, filtre LINEAR. Retest XIPLAUIN réussi en développement.')
    release['content_scope']['sprites'] += ' Compact V10 sur CHFB1, MOGH et MAKH, 39 feuilles.'
    content['generated_by'] = 'tools/build_volume_candidate.py'
    final_count, by_kind = installed_sizes(content['entries'])
    renderer_bytes = sum(row['bytes'] for row in renderer['files'])
    optimization.update(source_base_commit=commit, source_tree_fingerprints={
        relative(path): sha(path) for path in (
            DLL_SOURCE.parents[2] / 'src/iee/effect_animation_x4_registry.cpp',
            DLL_SOURCE.parents[2] / 'src/iee/core/effect_native_underlay.h',
            DLL_SOURCE.parents[2] / 'src/iee/creature_sprite_x2.cpp',
            DLL_SOURCE.parents[2] / 'src/iee/area_animation_x4_registry.cpp')},
        installed=dict(destinations=final_count, content_bytes=sum(by_kind.values()), by_kind=by_kind,
                       renderer_manifest_bytes=renderer_bytes,
                       baseline_content_bytes=sum(baseline[1].values()),
                       baseline_renderer_manifest_bytes=renderer_bytes - renderer_size + original_renderer_bytes))

    blocks = {MOD+name+'.json': json_bytes(data) for name, data in (
        ('content', content), ('components', components), ('release', release), ('renderer-bundle', renderer),
        ('runtime-compatibility', runtime), ('payload-layout', layout))}
    blocks.update({MOD+'release-reconciliation.json': reconciliation_bytes, MOD+OPTIMIZATION: json_bytes(optimization),
                   TP2: tp2.encode(), transport: ('\n'.join(kept) + '\n').encode(),
                   'BUILD-STATUS.txt': f'BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Final game lifecycle pending.\n'.encode()})
    build = json.loads(base.read(BUILD))
    changed = (set(base.namelist()) - removed) | files.keys()
    build.update(version=VERSION, source_archive_sha256=base_sha, content_entries=len(content['entries']),
        archive_payload_files=sum(name.startswith('bg2hd/payload/') for name in changed),
        content_manifest_sha256=sha_bytes(blocks[MOD+'content.json']), renderer_dll_sha256=dll_sha,
        validated_in_game=False, installed_payload=optimization['installed'])
    blocks[BUILD] = json_bytes(build)
    notes = (f'## {VERSION} — candidat local optimisé\n\n'
             '- Cartes PVRZ x4 RDO T=32.\n- Animations de zone et effets en x2 réel, registre V4.\n'
             '- Sprites IEECSZN V10 sur les trois familles retestées. Ankheg HD Nearest.\n'
             '- Validation visuelle complète et cycle de désinstallation Steam à confirmer.\n\n')
    changelog = base.read('CHANGELOG.md').decode('utf-8-sig').replace('\r\n', '\n')
    top, rest = changelog.split('\n', 1)
    blocks['CHANGELOG.md'] = (top + '\n\n' + notes + rest.lstrip('\n')).encode()
    for name in ('README.md', 'README_EN.md', 'README_FR.md', 'KNOWN_ISSUES.md'):
        blocks[name] = (RELEASE / name).read_bytes()
    return blocks, files, removed, optimization


def transfer_entry(base, output, entry, *, fixed_timestamp=False):
    """Copy an existing local ZIP member and rebuild its central directory entry."""
    base.fp.seek(entry.header_offset)
    header = base.fp.read(30)
    require(len(header) == 30 and header[:4] == b'PK\x03\x04' and not entry.flag_bits,
            f'Unsupported baseline ZIP member: {entry.filename}')
    name_size, extra_size = struct.unpack_from('<HH', header, 26)
    result = copy(entry)
    result.header_offset = output.fp.tell()
    result.extra = zipfile._strip_extra(entry.extra, (1,))
    if fixed_timestamp:
        # The local header stores DOS time and date as two little-endian words.
        header = header[:10] + struct.pack('<HH', 0, 33) + header[14:]
        result.date_time = ZIP_EPOCH
    output.fp.write(header)
    pending = name_size + extra_size + entry.compress_size
    while pending:
        data = base.fp.read(min(pending, 8 << 20))
        require(data, f'Truncated baseline ZIP member: {entry.filename}')
        output.fp.write(data)
        pending -= len(data)
    output.start_dir = output.fp.tell()
    output.filelist.append(result)
    output.NameToInfo[result.filename] = result
    output._didModify = True


def write_changed(output, name, path, digest, executor):
    info = zipfile.ZipInfo(name)
    info.file_size = path.stat().st_size
    info.compress_type = zipfile.ZIP_DEFLATED
    info._compresslevel = 1 if path.suffix.lower() == '.pvrz' else 4
    info.external_attr = 0o644 << 16
    checksum = hashlib.sha256()
    factory = zipfile._get_compressor
    if info.file_size >= 64 << 20:
        zipfile._get_compressor = lambda method, level=None: ParallelDeflate(executor)
    try:
        with path.open('rb') as source, output.open(info, 'w', force_zip64=info.file_size >= 2**31) as target:
            while data := source.read(CHUNK):
                checksum.update(data)
                target.write(data)
    finally:
        zipfile._get_compressor = factory
    require(checksum.hexdigest().upper() == digest, f'Release source differs: {path}')


def build(output, plan_only=False):
    base_sha = BASE.with_suffix('.zip.sha256').read_text(encoding='utf-8-sig').split()[0].upper()
    with zipfile.ZipFile(BASE) as base:
        expected = checksums(base)
        blocks, files, removed, optimization = project(base, expected, base_sha)
    print(json.dumps({key: optimization[key] for key in ('changed_rows', 'installed')}, indent=2), flush=True)
    if plan_only:
        return
    require(not output.exists(), f'Archive already exists: {output}')
    partial = output.with_suffix('.partial.zip')
    require(not partial.exists(), f'Incomplete archive already exists: {partial}')
    require(sha(BASE) == base_sha, 'Baseline archive SHA-256 differs')
    output.parent.mkdir(parents=True, exist_ok=True)
    replaced = set(blocks) | set(files) | removed | {CHECKS}
    with zipfile.ZipFile(BASE) as base, zipfile.ZipFile(partial, 'x') as out, ThreadPoolExecutor(WORKERS) as executor:
        for i, member in enumerate(sorted(base.infolist(), key=lambda entry: entry.header_offset), 1):
            if member.filename not in replaced:
                transfer_entry(base, out, member)
            if i % 5000 == 0:
                print(f'ZIP de référence : {i}/{len(base.infolist())} entrées parcourues', flush=True)
        for name in removed:
            expected.pop(name)
        for name, (path, digest) in files.items():
            write_changed(out, name, path, digest, executor)
            expected[name] = digest
        for name, data in blocks.items():
            out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
            expected[name] = sha_bytes(data)
        out.writestr(CHECKS, ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())),
                     compress_type=zipfile.ZIP_DEFLATED)
    print('Vérification SHA-256 de tous les membres du nouveau ZIP', flush=True)
    with zipfile.ZipFile(partial) as archive:
        require(checksums(archive) == expected, 'Compressed archive inventory differs')
        for i, (name, digest) in enumerate(expected.items(), 1):
            with archive.open(name) as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest().upper() == digest, f'ZIP entry differs: {name}')
            if i % 5000 == 0:
                print(f'{i}/{len(expected)} entrées du ZIP vérifiées', flush=True)
    digest = sha(partial)
    archive_bytes = partial.stat().st_size
    partial.rename(output)
    output.with_suffix('.zip.sha256').write_text(f'{digest}  {output.name}\n', encoding='ascii')
    result = dict(version=VERSION, zip_bytes=archive_bytes, zip_sha256=digest, zip_members=len(expected)+1,
                  baseline_zip_bytes=BASE.stat().st_size, installed=optimization['installed'],
                  sha256_verified_members=len(expected), ingame_validation='scoped-development')
    output.with_name('verification.json').write_bytes(json_bytes(result))
    print(json.dumps(result, indent=2), flush=True)


def sync(output):
    report = read(output.with_name('verification.json'))
    require(report['version'] == VERSION and report['zip_bytes'] == output.stat().st_size
            and report['zip_sha256'] == sha(output), 'Verified output archive differs')
    writes = []
    with zipfile.ZipFile(output) as archive, zipfile.ZipFile(BASE) as parent:
        for name in ('content', 'components', 'release', 'renderer-bundle', 'runtime-compatibility',
                     'release-reconciliation', 'payload-layout', OPTIMIZATION.removesuffix('.json')):
            filename = name + '.json'
            member = MOD+filename
            for path in (RELEASE / 'manifests' / filename, RELEASE / MOD / filename):
                previous = parent.read(member) if name != OPTIMIZATION.removesuffix('.json') else None
                writes.append((path, archive.read(member), previous))
        for name in (TP2, DLL, 'CHANGELOG.md'):
            writes.append((RELEASE / name, archive.read(name), parent.read(name)))
    for path, data, previous in writes:
        present = path.read_bytes() if path.exists() else None
        require(present in (previous, data), f'Local projection changed since the parent archive: {path}')
    for path, data, _ in writes:
        temporary = path.with_suffix(path.suffix + '.partial')
        temporary.write_bytes(data)
        temporary.replace(path)
    print('Manifestes, sources et miroir alpha.15 synchronisés', flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('plan', 'build', 'sync'))
    cli.add_argument('--output', type=Path)
    args = cli.parse_args()
    default = Path(get_path('installer_backup_root', required=True)) / 'installateur' / VERSION / 'volume-20261122-v1'
    target = args.output or default / f'BG2HD-{VERSION}-windows-local-alpha-deflate.zip'
    if args.action == 'sync':
        sync(target)
    else:
        build(target, plan_only=args.action == 'plan')
