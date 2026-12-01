"""Project the accepted next-release deltas onto the complete local alpha.19 package."""

import argparse
import json
from pathlib import Path
import re

from build_volume_candidate import COPY, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes
from prepare_menu_background_candidate import selection as background_selection
from project_patch_icons import project_patch_icons
from repack_local_candidate import carry_water_renderer, repack


VERSION = '0.1.0-alpha.20'
PARENT = '0.1.0-alpha.19'
INTERFACE = 'interface-installation-release-candidate.json'
PROJECTILES = 'projectile-motion-release-candidate.json'
EXTERIOR = 'ar0204-exterior-release-candidate.json'


def load(path):
    return json.loads(path.read_bytes())


def manifest(name):
    return load(RELEASE / 'manifests' / name)


def pin(data):
    return dict(bytes=len(data), sha256=sha_bytes(data))


def checked(path, record):
    data = path.read_bytes()
    require(len(data) == record['bytes'] and sha_bytes(data) == record['sha256'].upper(),
            f'Candidate input differs: {path}')
    return data


def project(base, build, args):
    require(build['version'] == PARENT, 'Expected alpha.19')
    release = json.loads(base.read(f'{MOD}release.json'))
    content = json.loads(base.read(f'{MOD}content.json'))
    runtime = json.loads(base.read(f'{MOD}runtime-compatibility.json'))
    optimization = json.loads(base.read(f'{MOD}optimization-release.json'))
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    require(tp2.count(f'VERSION ~{PARENT}~') == 1, 'Parent TP2 version differs')
    tp2 = tp2.replace(f'VERSION ~{PARENT}~', f'VERSION ~{VERSION}~')
    metadata = {}

    interface = manifest(INTERFACE)
    projectiles = manifest(PROJECTILES)
    exterior = manifest(EXTERIOR)
    core_copies = []
    game_options = interface['game_options']
    for info in game_options['files']:
        source = ROOT / info['source']
        data = source.read_bytes().replace(b'\r\n', b'\n')
        require(sha_bytes(data) == info['source_sha256_lf'], f'Menu source differs: {source}')
        if source.suffix == '.cpp':
            data = args.options_dll.read_bytes()
            require(data.startswith(b'MZ'), 'Options DLL is missing its PE header')
            basename = Path(info['destination']).name
        else:
            basename = source.name
        member = f'{game_options["archive_directory"]}/{basename}'
        metadata[member] = data
        info['package'] = dict(path=member, **pin(data))
        core_copies.append(f'  COPY ~{member}~ ~{info["destination"]}~\n')
    anchor = '  ACTION_IF preflight_result != 0 THEN BEGIN FAIL @17 END\n'
    require(tp2.count(anchor) == 1, 'Core preflight insertion point differs')
    tp2 = tp2.replace(anchor, anchor + ''.join(core_copies), 1)

    background = load(args.background / 'content-delta.json')
    bg_manifest = load(ROOT / background_selection)
    rows = {row['destination'].lower(): row for row in content['entries']}
    registry = rows[background['replace_destination'].lower()]
    background_sources = {row['destination']: row['source'] for row in bg_manifest['release']['files']}
    background_copies = []
    for asset in background['files']:
        member, dest = asset['archive_path'], asset['destination']
        data = checked(args.background / member, asset)
        metadata[member] = data
        row = dict(registry, destination=dest)
        row.update(pin(data), source=background_sources.get(dest, (args.background / member).relative_to(ROOT).as_posix()),
                   source_run=Path(background_selection).parent.as_posix(), model='GUIBG-ImageGen')
        if dest == background['replace_destination']:
            registry.update(row)
        else:
            require(dest.lower() not in rows, f'Existing menu background destination: {dest}')
            content['entries'].append(row)
            background_copies.append(f'  COPY_LARGE ~{member}~ ~{dest}~\n')
    patch = background['menu_patch']
    metadata[patch] = (args.background / patch).read_bytes()
    registry_member = next(row['archive_path'] for row in background['files']
                           if row['destination'] == background['replace_destination'])
    anchor = f'  COPY_LARGE ~{registry_member}~ ~{background["replace_destination"]}~\n'
    require(tp2.count(anchor) == 1, 'Component 120 atlas registry insertion point differs')
    tp2 = tp2.replace(anchor, anchor + ''.join(background_copies) + f'  INCLUDE ~{patch}~\n', 1)

    verification = exterior['assets']
    proof = (ROOT / verification['verification']).read_bytes().replace(b'\r\n', b'\n')
    require(sha_bytes(proof) == verification['verification_sha256_lf'], 'AR0204 verification differs')
    pages = json.loads(proof)['files']
    require(len(pages) == verification['count'], 'AR0204 page count differs')
    copy_rules = {dest.lower(): member for member, dest in COPY.findall(tp2)}
    old_pages = set()
    for name, hashes in pages.items():
        dest = 'override/' + name
        row = rows[dest.lower()]
        source = args.exterior / name
        data = source.read_bytes()
        before, after = hashes['before'].upper(), hashes['after'].upper()
        require(row['area'] == 'AR0204' and row['sha256'] == before and sha_bytes(data) == after,
                f'AR0204 source or replacement differs: {name}')
        old = copy_rules[dest.lower()]
        new = f'bg2hd/payload/map-shared-pages/{after}.PVRZ'
        match = f'~{old}~ ~{row["destination"]}~'
        require(tp2.count(match) == 1, f'Expected a single copy for {dest}')
        tp2 = tp2.replace(match, f'~{new}~ ~{row["destination"]}~', 1)
        row.update(pin(data), source=source.relative_to(ROOT).as_posix(),
                   source_run=args.exterior.relative_to(ROOT).as_posix())
        metadata[new] = data
        old_pages.add(old)
    removed = old_pages - {member for member, _ in COPY.findall(tp2)}

    splash_ref = interface['visual_installer']['reference_banner']
    splash = checked(ROOT / splash_ref['source'], splash_ref)
    splash_member = interface['game_startup']['archive_path']
    interface['game_startup']['reference_banner'] = splash_ref.copy()
    panorama = ROOT / splash_ref['source'].replace('/avec-titre-et-logo/', '/sans-titre-ni-logo/')
    renderer_banner = panorama.read_bytes()
    interface['visual_installer']['reference_banner'] = dict(
        splash_ref, source=panorama.relative_to(ROOT).as_posix()) | pin(renderer_banner)
    gui = args.gui.read_bytes()
    require(renderer_banner in gui, 'Graphical installer lacks the current panorama')
    metadata[splash_member] = splash
    runtime['startup_splash']['image'] = pin(splash)
    for path in ('Install-BG2HD.ps1', 'bg2hd-install-selection.ps1', 'bg2hd-config.ps1'):
        member = f'bg2hd/tools/{path}'
        metadata[member] = (RELEASE / member).read_bytes()
        if path != 'bg2hd-config.ps1':
            require(metadata[member] in gui, f'GUI and package scripts differ: {path}')
    options = (RELEASE / 'manifests/install-options.json').read_bytes()
    require(options in gui and sha_bytes(options.replace(b'\r\n', b'\n')) == interface['visual_installer']['catalog_sha256_lf'],
            'GUI and package catalogs differ')
    metadata[f'{MOD}install-options.json'] = options

    for owner, sections in projectiles['owned_ini_keys'].items():
        for section, values in sections.items():
            runtime['owned_ini_keys'][owner][section].update(values)
    by_destination, by_kind = installed_sizes(content['entries'])
    sizes = dict(destinations=by_destination, by_kind=by_kind, content_bytes=sum(by_kind.values()))
    optimization['installed'].update(sizes)
    build['installed_payload'].update(sizes)
    build.update(version=VERSION, validated_in_game=False,
                 content_entries=len(content['entries']),
                 game_options=[info['package'] for info in game_options['files']],
                 source_archive_sha256=args.source.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper())
    build['installer_choices']['sha256'] = sha_bytes(options)
    build['archive_payload_files'] += (sum(name.startswith('bg2hd/payload/') and name not in base.NameToInfo
                                          for name in metadata) - len(removed))
    release['version'] = VERSION
    release['blocking_conditions'] += ['alpha20-combined-clean-install-and-upgrade-lifecycle-pending',
                                       'guibg-public-distribution-rights-review-pending']
    for name in (INTERFACE, PROJECTILES, EXTERIOR):
        if f'manifests/{name}' not in release['manifest_files']:
            release['manifest_files'].append(f'manifests/{name}')
    release['content_scope']['next_interface_candidate'] = f'manifests/{INTERFACE}'
    release['content_scope']['next_projectile_motion_candidate'] = f'manifests/{PROJECTILES}'
    release['content_scope']['ar0204_exterior_candidate'] = f'manifests/{EXTERIOR}'
    interface['validation']['combined_release'] = 'local-package-lifecycle-pending'
    interface['validation']['reference_banner'] = 'gui-panorama-and-game-splash-hashes-verified'
    projectiles['integration_status'] = exterior['integration_status'] = 'local-package-lifecycle-pending'

    metadata.update({TP2: tp2.encode('utf-8'),
                     f'{MOD}content.json': json_bytes(content),
                     f'{MOD}runtime-compatibility.json': json_bytes(runtime),
                     f'{MOD}optimization-release.json': json_bytes(optimization),
                     f'{MOD}release.json': json_bytes(release),
                     f'{MOD}{INTERFACE}': json_bytes(interface),
                     f'{MOD}{PROJECTILES}': json_bytes(projectiles),
                     f'{MOD}{EXTERIOR}': json_bytes(exterior),
                     f'{MOD}licenses-and-exclusions.json':
                         (RELEASE / 'manifests/licenses-and-exclusions.json').read_bytes().replace(b'\r\n', b'\n')})
    build['content_manifest_sha256'] = sha_bytes(metadata[f'{MOD}content.json'])
    for name in ('README.md', 'README_FR.md', 'README_EN.md', 'CHANGELOG.md', 'docs/LOCALIZATION.md',
                 'docs/INTERFACE_INSTALLATION_RELEASE.md', 'docs/MANIFESTS.md'):
        metadata[name] = (RELEASE / name).read_bytes().replace(b'\r\n', b'\n')
    label = '## Prochaine release · préparation'.encode('utf-8')
    metadata['CHANGELOG.md'] = metadata['CHANGELOG.md'].replace(
        label, f'## {VERSION} — candidat local'.encode('utf-8'), 1)
    metadata['BUILD-STATUS.txt'] = f'BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Game lifecycle pending.\n'.encode()
    project_patch_icons(base, build, metadata, args.launcher.read_bytes(), gui)
    return metadata, removed


def renderer_update(base, build, metadata):
    carry_water_renderer(base, build, metadata)
    candidate = manifest(PROJECTILES)['renderer']
    names = ('renderer-bundle', 'runtime-compatibility', 'release-reconciliation', 'optimization-release')
    bundle, runtime, reconciliation, optimization = (json.loads(metadata[f'{MOD}{name}.json']) for name in names)
    water = runtime['renderer']['map_water_runtime']
    require(water['build_contract'] == candidate['map_water_runtime']['build_contract'], 'Route 2 contract differs')
    for ref in candidate['files']:
        data = checked(ROOT / ref['source'], ref)
        path = ref['path']
        entry, = [row for row in bundle['files'] if row['path'] == path]
        entry.update(pin(data))
        metadata[f'bg2hd/renderer/{path}'] = data
        if path.endswith('.dll'):
            require(water['build_contract'].encode('ascii') in data, 'DLL misses Route 2 contract')
            digest = sha_bytes(data)
            water['dll_sha256'] = digest
            reconciliation['renderer'].update(sha256=digest, source=ref['source'])
            build['renderer_dll_sha256'] = optimization['renderer_sha256'] = digest
    for runtime_pin in ('active_development_install', 'reproducible_source_build'):
        record = runtime['renderer'][runtime_pin]
        if 'dll_sha256' in record:
            record['dll_sha256'] = build['renderer_dll_sha256']
    water['evidence'].update(pin(json_bytes(reconciliation)))
    size = sum(row['bytes'] for row in bundle['files'])
    build['installed_payload']['renderer_manifest_bytes'] = optimization['installed']['renderer_manifest_bytes'] = size
    for name, data in zip(names, (bundle, runtime, reconciliation, optimization)):
        metadata[f'{MOD}{name}.json'] = json_bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('source', 'output', 'launcher', 'gui', 'options-dll', 'background', 'exterior'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    args.background = args.background.resolve()
    args.exterior = args.exterior.resolve()
    repack(args.source, args.output, project=lambda base, build: project(base, build, args),
           renderer_update=renderer_update, plan=args.plan)


if __name__ == '__main__':
    main()
