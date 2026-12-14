"""Rebuild beta.2 r10 from the retained r9 archives, preserving the decor variants."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, MOD, ROOT, TP2, checksums, installed_sizes, json_bytes, require, sha, sha_bytes
from prepare_alpha20_r20 import INTERFACE
from prepare_beta2_r6 import DIST, RELEASE, project_combined_renderer, write_archive
from prepare_beta2_r9_area_x2 import area_contract
from project_patch_icons import OPTIMIZATION, RUNTIME
from project_ui_buttons import CONTENT, project as project_ui


VERSION = '0.1.0-beta.2'
REVISION = 'r10'
WORK = ROOT / 'build/beta2-r10'
HANDOFF = ROOT / 'pipeline/water/requests/water-motion-test-20261213-v1/reprise-release.json'
REGISTRY = WORK / 'water-registry.json'
RENDERER = WORK / 'renderer-ninja/InfinityEngine-Enhancer.dll'
ENGINE_TOOLS = ROOT / 'engine/InfinityEngine-Enhancer/source-patchee/tools'
sys.path.insert(0, str(ENGINE_TOOLS))
from generate_water_route2_registry import (  # noqa: E402
    default_input, generate, registry_sha256_lf, verify_content_pages, verify_dll_contract,
)

BUNDLE = MOD + 'renderer-bundle.json'
RECONCILIATION = MOD + 'release-reconciliation.json'
REGISTRY_MEMBER = MOD + 'water-route2-r10.json'
OPENING_PLAN = MOD + 'map-opening-install.json'
OPENING_CANDIDATE = MOD + 'map-opening-release-candidate.json'
LAYOUT = MOD + 'payload-layout.json'
ASSEMBLIES = MOD + 'map-release-assemblies.json'
OPTIONS_SOURCE = 'interface/menus-options-bg2ee/bg2hd-options/BG2HDOPT.menu'
OPTIONS_SHA = 'DBC45D715CF156B575F7FED89A6F3218DB38D1286AB916BE96320E141B7DB53B'
COPY = re.compile(r'(?im)^\s*COPY(?:_LARGE)?\s+~([^~]+)~\s+~([^~]+)~')


def load(path):
    return json.loads(path.read_bytes())


def pin(data):
    return dict(bytes=len(data), sha256=sha_bytes(data))


def approved_data(row):
    data = (ROOT / row['source']).read_bytes()
    require(sha_bytes(data) == row['sha256'], f"Validated input differs: {row['source']}")
    return data


def registry_bytes(handoff):
    reference = handoff['reference_registry']
    original = ROOT / reference['path']
    require(registry_sha256_lf(original) == reference['sha256_lf'], 'Baseline registry differs')
    registry = load(original)
    entries = {row['id']: row for row in registry['entries']}
    strengths = handoff['approved_strength']
    require(len(strengths) == len({row['id'] for row in strengths}) == 40, 'Unexpected approved identities')
    for row in strengths:
        entry = entries[row['id']]
        overlay = entry['overlay']
        require((entry['wed']['resref'], overlay['tis_resref'], overlay['slot']) ==
                (row['wed'], row['overlay'], row['slot']), f"Route 2 identity differs: {row['id']}")
        entry['approved_strength'] = row['approved_strength']
    wed_hits = Counter()
    maps = handoff['map_overrides']
    for entry in entries.values():
        wed = entry['wed']
        member = wed['resref'] + '.WED'
        if member in maps:
            wed['sha256'] = maps[member]['sha256']
            wed_hits[member] += 1
        for page in entry['base_tis']['pages'] + entry['overlay']['pages']:
            override = maps.get(page['resref'] + '.PVRZ')
            if override:
                page.update(pin(approved_data(override)))
    require(wed_hits == {'AR1401.WED': 8, 'AR5204.WED': 8}, f'Unexpected lava identities: {wed_hits}')
    for row in maps.values():
        approved_data(row)
    return json_bytes(registry)


def prepare_registry():
    require(default_input() == ROOT / load(HANDOFF)['reference_registry']['path'],
            'Current Route 2 registry differs from the QA baseline')
    WORK.mkdir(parents=True, exist_ok=True)
    data = registry_bytes(load(HANDOFF))
    if REGISTRY.exists():
        require(REGISTRY.read_bytes() == data, 'Existing r10 build registry differs')
    else:
        with REGISTRY.open('xb') as stream:
            stream.write(data)
    generate(REGISTRY)
    print(f'{REGISTRY}: {registry_sha256_lf(REGISTRY)}', flush=True)


def archive_path(revision, variant):
    return DIST / f'BG2HD-{VERSION}-windows-local-{revision}-area-animations-{variant}.zip'


def receipt_path(revision, variant):
    return RELEASE / f'manifests/local-archive-beta.2-{revision}-area-animations-{variant}.json'


def add_refresh(runtime, component_id, destination, digest):
    refresh = runtime['renderer']['startup_loading']['refresh_components']
    targets = [row for row in refresh if row['component_id'] == component_id]
    if not targets:
        targets = [{'component_id': component_id, 'files': {}}]
        refresh.extend(targets)
    target, = targets
    target['files'][destination] = digest


def project_maps(parent, metadata, runtime, content, maps):
    tp2 = metadata[TP2].decode('utf-8')
    copy = {destination.upper(): member for member, destination in COPY.findall(tp2)}
    manifest = {row['destination'].upper(): row for row in content['entries']}
    layout = json.loads(parent.read(LAYOUT))
    assemblies = json.loads(parent.read(ASSEMBLIES))
    opening = json.loads(metadata[OPENING_PLAN])
    aliases = {row['wed'].upper(): row for row in opening['variants']}
    removed = set()
    for name, approved in maps.items():
        dest = 'override/' + name
        member = copy[dest.upper()]
        row = manifest[dest.upper()]
        require(sha_bytes(parent.read(member)) == row['sha256'], f'Parent entry differs: {dest}')
        data = approved_data(approved)
        if '/map-shared-pages/' in member:
            require(tp2.count(member) == 1, f'Shared source still in use: {member}')
            new_member = f"bg2hd/payload/map-shared-pages/{approved['sha256']}.PVRZ"
            require(new_member not in parent.NameToInfo and new_member not in metadata, new_member)
            layout_key = f"{row['component_id']}/{row['destination']}"
            require(layout['map_copy_sources'][layout_key] == member, f'Layout differs: {dest}')
            layout['map_copy_sources'][layout_key] = new_member
            tp2 = tp2.replace(member, new_member, 1)
            removed.add(member)
            member = new_member
        if name.endswith('.WED'):
            alias = aliases[Path(name).stem]
            require(alias['slot'] == -1 and alias['wedHash'] == row['sha256'],
                    f'The component 6000 alias is not detached: {name}')
            alias['wedHash'] = approved['sha256']
        row.update(pin(data), source=approved['source'], source_run=str(Path(approved['source']).parent.as_posix()))
        metadata[member] = data
        add_refresh(runtime, row['component_id'], row['destination'], row['sha256'])
        assembly, = (item for item in assemblies['variants'] if item['area'] == row['area'])
        assembly.setdefault('release_overrides', []).append(dict(name=name, **approved, bytes=len(data)))
    metadata.update({TP2: tp2.encode('utf-8'), LAYOUT: json_bytes(layout), ASSEMBLIES: json_bytes(assemblies),
                     OPENING_PLAN: json_bytes(opening)})
    candidate = json.loads(metadata[OPENING_CANDIDATE])
    candidate['package']['install_plan_sha256'] = sha_bytes(metadata[OPENING_PLAN])
    metadata[OPENING_CANDIDATE] = json_bytes(candidate)
    return removed


def project_options(parent, build, metadata, runtime):
    data = (ROOT / OPTIONS_SOURCE).read_text(encoding='utf-8').encode('utf-8')
    require(sha_bytes(data) == OPTIONS_SHA, 'Validated options menu differs')
    interface = json.loads(parent.read(INTERFACE))
    row, = (item for item in interface['game_options']['files'] if item['source'] == OPTIONS_SOURCE)
    member = row['package']['path']
    previous, = (item for item in build['game_options'] if item['path'] == member)
    require(previous == row['package'] and sha_bytes(parent.read(member)) == previous['sha256'],
            'Parent options menu pins differ')
    previous.update(pin(data))
    row.update(source_sha256_lf=OPTIONS_SHA, package=previous)
    runtime['beta_reporter']['core_files'][row['destination']] = OPTIONS_SHA
    metadata.update({INTERFACE: json_bytes(interface), member: data})


def project_water_runtime(metadata, build, runtime, handoff, contract, registry):
    bundle = json.loads(metadata[BUNDLE])
    for name, record in handoff['shaders'].items():
        path = 'override/' + name
        data = approved_data(record)
        file, = (item for item in bundle['files'] if item['path'] == path)
        file.update(pin(data))
        metadata['bg2hd/renderer/' + path] = data
    bundle['build_environment'] = {
        'cmake': '4.0.2',
        'generator': 'Ninja x64',
        'compiler': 'MSVC 19.29.30158.0',
        'build_type': 'Release',
        'command': 'tools/Build-BG2HDBeta2R10Renderer.ps1',
    }
    renderer_bytes = sum(item['bytes'] for item in bundle['files'])
    build['installed_payload']['renderer_manifest_bytes'] = renderer_bytes
    water = runtime['renderer']['map_water_runtime']
    water.update(build_contract=contract, registry_sha256=sha_bytes(registry), registry=REGISTRY_MEMBER)
    reconciliation = json.loads(metadata[RECONCILIATION])
    reconciliation['water'].update(registry_fingerprint=contract, r10_handoff=HANDOFF.relative_to(ROOT).as_posix())
    reconciliation['water']['route2_restoration']['registry_sha256'] = water['registry_sha256']
    metadata[RECONCILIATION] = json_bytes(reconciliation)
    water['evidence'].update(pin(metadata[RECONCILIATION]))
    metadata[BUNDLE] = json_bytes(bundle)
    metadata[REGISTRY_MEMBER] = registry
    return renderer_bytes


def projection(parent, variant, parent_digest, renderer_path):
    handoff = load(HANDOFF)
    registry = REGISTRY.read_bytes()
    require(registry == registry_bytes(handoff), 'Build registry differs from validated inputs')
    contract = verify_dll_contract(renderer_path, REGISTRY)
    renderer = renderer_path.read_bytes()
    require(b'ui-review-atlases.txt' in renderer, 'The renderer is missing dedicated UI atlas support')
    for name in ('AR1401.WED', 'AR5204.WED'):
        require(renderer.count(bytes.fromhex(handoff['map_overrides'][name]['sha256'])) == 8,
                f'Renderer does not embed all eight identities of {name}')
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant']) == (VERSION, 'r9', variant),
            f'Invalid r9 {variant} parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    renderer_metadata = {}
    project_combined_renderer(parent, build, renderer_metadata, renderer_path, water_contract=contract)
    metadata, removed = project_ui(parent, build)
    require(not removed, 'Unexpected UI member removal')
    ui_runtime = json.loads(metadata[RUNTIME])
    runtime = json.loads(renderer_metadata.pop(RUNTIME))
    runtime['renderer']['startup_loading']['refresh_components'] = (
        ui_runtime['renderer']['startup_loading']['refresh_components'])
    renderer_metadata.pop(OPTIMIZATION)
    metadata.update(renderer_metadata)
    content = json.loads(metadata[CONTENT])
    removed = project_maps(parent, metadata, runtime, content, handoff['map_overrides'])
    project_options(parent, build, metadata, runtime)
    renderer_bytes = project_water_runtime(metadata, build, runtime, handoff, contract, registry)
    destinations, by_kind = installed_sizes(content['entries'])
    sizes = dict(destinations=destinations, by_kind=by_kind, content_bytes=sum(by_kind.values()),
                 renderer_manifest_bytes=renderer_bytes)
    build['installed_payload'].update(sizes)
    metadata[CONTENT] = json_bytes(content)
    build['content_manifest_sha256'] = sha_bytes(metadata[CONTENT])
    optimization = json.loads(metadata[OPTIMIZATION])
    optimization['installed'].update(sizes)
    optimization['renderer_sha256'] = build['renderer_dll_sha256']
    metadata[OPTIMIZATION] = json_bytes(optimization)
    shipped = {row['destination']: row['sha256'].upper() for row in content['entries']}
    for target in runtime['renderer']['startup_loading']['refresh_components']:
        for dest, digest in target['files'].items():
            require(dest not in shipped or digest.upper() == shipped[dest], f'Stale upgrade pin: {dest}')
    metadata[RUNTIME] = json_bytes(runtime)
    area_contract(metadata[TP2].decode('utf-8'), parent.read('bg2hd/tools/bg2hd-map-events.ps1').decode('utf-8-sig'))
    expected = checksums(parent)
    for member in removed:
        del expected[member]
    pages = verify_content_pages(content['entries'], REGISTRY)
    routed_pages = set()
    for member, dest in COPY.findall(metadata[TP2].decode('utf-8')):
        normalized = dest.lower()
        if normalized in pages:
            size, digest = pages[normalized]
            actual = pin(metadata[member]) if member in metadata else {
                'bytes': parent.getinfo(member).file_size, 'sha256': expected[member]}
            require(actual == {'bytes': size, 'sha256': digest}, f'Route 2 payload differs: {dest}')
            routed_pages.add(normalized)
    require(routed_pages == pages.keys(), 'TP2 misses Route 2 pages')

    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (
        header + f'\n\n## {VERSION} {REVISION} (animations de décor {variant})\n\n'
        '- Boutons HD, marqueurs de carte, horloge de pause animée et coches des options corrigées.\n'
        '- Réglages d’eau Route 2 validés et retouches sur AR0603, AR1401 et AR5204.\n\n'
        + history.lstrip('\n')).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (
        f'BG2 HD Visual Project {VERSION} {REVISION} - {variant} area animations variant\n'
        'BETA LOCALE. Steam lifecycle pending.\n').encode('ascii')
    metadata[BUILD] = json_bytes(build)
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    return build, expected, metadata


def verify_variant(path, variant):
    receipt = load(receipt_path('r9', variant))
    with ZipFile(archive_path('r9', variant)) as parent, ZipFile(path) as output:
        build, expected, _ = projection(parent, variant, receipt['archive']['sha256'], RENDERER)
        require(checksums(output) == expected, 'Variant inventory or checksums differ from the r9 projection')
        require(json.loads(output.read(BUILD)) == build, 'Variant build manifest differs')
        require(set(output.namelist()) == set(expected) | {CHECKS}, 'Variant member inventory differs')
    print(f'BETA2_R10_AREA_{variant.upper()}=PASSED', flush=True)


def package(variant, plan_only):
    receipt = load(receipt_path('r9', variant))
    source = archive_path('r9', variant)
    output = archive_path(REVISION, variant)
    partial = output.with_suffix('.partial.zip')
    sidecar = output.with_suffix('.zip.sha256')
    record_path = receipt_path(REVISION, variant)
    parent_digest = receipt['archive']['sha256']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    if not plan_only:
        require(not any(path.exists() for path in (output, partial, sidecar, record_path)),
                'An r10 artifact already exists; preserve it and check its status')
        require(sha(source) == parent_digest, 'Parent r9 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, variant, parent_digest, RENDERER)
        print(f'{variant}: {len(metadata)} changed members, {len(expected) + 1} final members', flush=True)
        if plan_only:
            return
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, area_animation_variant=variant,
                  builder=f'tools/prepare_beta2_r10_area_{variant}.py',
                  parent=dict(revision='r9', sha256=parent_digest), parent_archive_sha256=parent_digest,
                  renderer_sha256=build['renderer_dll_sha256'],
                  fix='Validated UI buttons, options checkmarks, Route 2 water and map assets',
                  qualification=dict(packaged_payload='Phase6B, checked against retained r9 parent',
                                     packaged_steam_lifecycle='pending', public_distribution='blocked'))
    record['archive'] = dict(path=output.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected) + 1, content_entries=build['content_entries'])
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {output.name}\n')
    with record_path.open('xb') as stream:
        stream.write(json_bytes(record))
    print(f'{output.name}: {digest}', flush=True)


def main(fixed_variant=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if fixed_variant is None:
        parser.add_argument('--variant', choices=('x2', 'x4'))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--registry', action='store_true')
    mode.add_argument('--verify', type=Path)
    mode.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.registry:
        prepare_registry()
        return
    variant = fixed_variant or args.variant
    if not variant:
        parser.error('--variant is required')
    if args.verify:
        verify_variant(args.verify, variant)
    else:
        package(variant, args.plan)


if __name__ == '__main__':
    main()
