"""Project the startup renderer onto the verified Route 2 package."""

import argparse
import json
from pathlib import Path
import re
import struct

from build_volume_candidate import MOD, RELEASE, ROOT, TP2, json_bytes, require, sha_bytes
from repack_local_candidate import carry_water_renderer, repack
from workspace_paths import get_path


MANIFEST = 'startup-release-candidate.json'
RENDERER_FILES = ('InfinityEngine-Enhancer.dll', 'InfinityEngine-Enhancer.sample.ini')
SPLASH_FILES = {'launcher': 'BG2HD-Splash.exe', 'image': 'BG2HD-Startup.png'}


def load_candidate():
    data = (RELEASE / 'manifests' / MANIFEST).read_bytes()
    candidate = json.loads(data)
    renderer = candidate['renderer']
    require(candidate['schema_version'] == 1, 'Invalid startup manifest version')
    require(tuple(row['path'] for row in renderer['files']) == RENDERER_FILES,
            'Unexpected startup renderer inventory')
    for related in (renderer, candidate['startup_splash']):
        for path, digest in related['source_sha256_lf'].items():
            require(sha_bytes((ROOT / path).read_bytes().replace(b'\r\n', b'\n')) == digest,
                    f'Startup source differs: {path}')
    for row in candidate['eeex']['development_patches']:
        patch = (ROOT / row['patch']).read_bytes().replace(b'\r\n', b'\n')
        require(sha_bytes(patch) == row['patch_sha256_lf'], f'EEex source patch differs: {row["patch"]}')
    return candidate, data


def release_projection(candidate, candidate_bytes, base, build):
    version = candidate['version']
    parent = candidate['parent']
    release = json.loads(base.read(f'{MOD}release.json'))
    require(release['version'] == parent['version'] == build['version'], 'Wrong startup parent version')
    require(release['release_status'] == 'blocked', 'Expected a local package awaiting lifecycle QA')
    release['version'] = version
    release['manifest_files'].append(f'manifests/{MANIFEST}')
    release['content_scope']['startup'] = ('Deferred UI atlases, parallel Route 2 validation and batched renderer hooks. '
                                           '1080p Athkatla splash for Steam and the HD shortcut, following the saved game display. '
                                           'Uses the official external EEex dependency.')
    tp2, count = re.subn(rb'(?m)^VERSION ~' + re.escape(parent['version'].encode()) + rb'~(?=\r?$)',
                         f'VERSION ~{version}~'.encode(), base.read(TP2))
    require(count == 1, 'Unexpected parent TP2 version')
    change = base.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    changelog = (change[0].rstrip() + f'\n\n## {version} — candidat local\n\n'
                 '- Prépare les atlas UI par écran, valide l’eau Route 2 en parallèle et regroupe les hooks de rendu.\n'
                 '- Affiche la bannière d’Athkatla 1080p sur l’écran du jeu pendant le lancement HD.\n'
                 '- Conserve EEex officiel comme dépendance externe.\n\n' + change[1].lstrip())
    build.update(version=version, source_archive_sha256=parent['sha256'], validated_in_game=False)
    return {
        f'{MOD}release.json': json_bytes(release),
        f'{MOD}{MANIFEST}': candidate_bytes,
        TP2: tp2,
        'CHANGELOG.md': changelog.encode(),
        'BUILD-STATUS.txt': f'BG2 HD Visual Project {version}\nLOCAL CANDIDATE. Game lifecycle pending.\n'.encode(),
    }, set()


def startup_renderer(candidate, base, build, metadata):
    carry_water_renderer(base, build, metadata)

    def manifest(name):
        return json.loads(metadata[f'{MOD}{name}.json'])

    renderer = candidate['renderer']
    bundle = manifest('renderer-bundle')
    runtime = manifest('runtime-compatibility')
    optimization = manifest('optimization-release')
    reconciliation = manifest('release-reconciliation')
    require(bundle['bundle_id'] == renderer['working_base_bundle_id'], 'Unexpected parent renderer bundle')
    for row in renderer['files']:
        payload = (RELEASE / row['source']).read_bytes()
        require((len(payload), sha_bytes(payload)) == (row['bytes'], row['sha256']),
                f'Startup renderer input differs: {row["path"]}')
        entry, = [file for file in bundle['files'] if file['path'] == row['path']]
        entry.update(bytes=row['bytes'], sha256=row['sha256'])
        metadata[f'bg2hd/renderer/{row["path"]}'] = payload

    for section, keys in renderer['owned_ini_keys'].items():
        runtime['owned_ini_keys']['core-steam'][section].update(keys)
    bundle.update(bundle_id=renderer['bundle_id'], build_environment=renderer['build_environment'])
    add_splash(candidate['startup_splash'], runtime, metadata)

    dll = renderer['files'][0]
    scope = f'manifests/{MANIFEST}'
    binding = runtime['renderer']
    binding['active_development_install'].update(bytes=dll['bytes'], sha256=dll['sha256'], qa_evidence=scope)
    binding['reproducible_source_build'].update(output_bytes=dll['bytes'], output_sha256=dll['sha256'],
                                               build_status=f'Local startup build, source fingerprints in {scope}.')
    binding['map_water_runtime']['dll_sha256'] = dll['sha256']
    reconciliation['renderer'].update(sha256=dll['sha256'], startup_candidate=scope)
    evidence = json_bytes(reconciliation)
    binding['map_water_runtime']['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    optimization.update(version=candidate['version'], parent_version=candidate['parent']['version'],
                        parent_zip_sha256=candidate['parent']['sha256'], renderer_sha256=dll['sha256'],
                        startup_candidate=scope)
    renderer_bytes = sum(file['bytes'] for file in bundle['files'])
    optimization['installed']['renderer_manifest_bytes'] = renderer_bytes
    build['installed_payload']['renderer_manifest_bytes'] = renderer_bytes
    splash_bytes = sum(runtime['startup_splash'][role]['bytes'] for role in SPLASH_FILES)
    optimization['installed']['startup_splash_bytes'] = splash_bytes
    build['installed_payload']['startup_splash_bytes'] = splash_bytes
    build['renderer_dll_sha256'] = dll['sha256']
    metadata.update({f'{MOD}renderer-bundle.json': json_bytes(bundle),
                     f'{MOD}runtime-compatibility.json': json_bytes(runtime),
                     f'{MOD}optimization-release.json': json_bytes(optimization),
                     f'{MOD}release-reconciliation.json': evidence})


def add_splash(splash, runtime, metadata):
    pin = {'monitor': splash['monitor']}
    for role, name in SPLASH_FILES.items():
        row = splash[role]
        require(row['path'] == name, f'Unexpected splash file: {row["path"]}')
        source = ROOT / row['source']
        # A previous reference keeps its original bytes under the ordinary name.
        if role == 'image' and not source.is_file() and source.stem.endswith('-REF'):
            source = source.with_name(source.stem.removesuffix('-REF') + source.suffix)
        data = source.read_bytes()
        require((len(data), sha_bytes(data)) == (row['bytes'], row['sha256']), f'Splash input differs: {name}')
        if role == 'image':
            require(data[:16] == b'\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR' and
                    struct.unpack_from('>II', data, 16) == tuple(splash['image_dimensions']) == (1920, 1080),
                    'Expected the 1920 × 1080 splash PNG')
        pin[role] = {key: row[key] for key in ('bytes', 'sha256')}
        metadata[f'bg2hd/startup/{name}'] = data
    runtime['startup_splash'] = pin
    runtime['steam_launch_contract'].update(installed_steam_shim='Baldur.exe becomes the verified BG2HD splash launcher',
                                            desktop_shortcut_target='Baldur.exe')
    for path in ('bg2hd/tools/bg2hd-steam.ps1', 'bg2hd/tools/Install-BG2HD.ps1', 'docs/STEAM_INTEGRATION.md'):
        metadata[path] = (RELEASE / path).read_bytes()
    metadata['bg2hd/tools/BG2HD.ico'] = (RELEASE / 'bootstrap/BG2HD.ico').read_bytes()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('plan', 'build'))
    parser.add_argument('--parent', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    candidate, data = load_candidate()
    if args.parent is None:
        args.parent = get_path('installer_backup_root', required=True) / candidate['parent']['relative_to_installer_backup_root']
    if args.output is None:
        version = candidate['version']
        args.output = RELEASE / 'dist-local' / version / f'BG2HD-{version}-windows-local-phase6b.zip'
    parent_sha = args.parent.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()
    require(parent_sha == candidate['parent']['sha256'], 'Unexpected parent ZIP pin')
    repack(args.parent, args.output, plan=args.action == 'plan',
           project=lambda base, build: release_projection(candidate, data, base, build),
           renderer_update=lambda base, build, metadata: startup_renderer(candidate, base, build, metadata))


if __name__ == '__main__':
    main()
