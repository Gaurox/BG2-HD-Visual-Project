"""Repackage the verified alpha.18 archive with the alpha.19 installer menu."""

import argparse
import json
from pathlib import Path
import re

from build_volume_candidate import MOD, RELEASE, TP2, json_bytes, require, sha_bytes
from repack_local_candidate import repack

PARENT = '0.1.0-alpha.18'
VERSION = '0.1.0-alpha.19'
OPTIONS = 'install-options.json'


def project(base, build, parent_sha):
    release = json.loads(base.read(f'{MOD}release.json'))
    require(build['version'] == release['version'] == PARENT, 'Wrong installer menu parent')
    options = (RELEASE / 'manifests' / OPTIONS).read_bytes().replace(b'\r\n', b'\n')
    menu = json.loads(options)
    components = {row['id']: row for row in json.loads(base.read(f'{MOD}components.json'))['components']}
    selected = {menu['core'], menu['map_opening']}
    for option in menu['options']:
        if 'match' in option:
            ids = {i for i, row in components.items() if re.fullmatch(option['match'], row['label'])}
            require(ids, f"Empty installer option: {option['key']}")
            selected.update(ids)
        else:
            selected.update(option['components'])
    selected.update(row['component'] for row in menu['interface_options'])
    require(selected <= components.keys(), 'Installer menu references an unknown component')
    effects = next(row for row in menu['options'] if row['key'] == 'effects')
    require(set(effects['components']) == {4100, 4320} and 4100 in components[4320]['depends_on'],
            'Ground icon component must be available with the effects renderer')

    release['version'] = VERSION
    release['manifest_files'].append('manifests/' + OPTIONS)
    release['content_scope']['installer_choices'] = (
        'Full installation, family and area selection, or detailed WeiDU menu. '
        'Ground icons are offered with effects. Existing selections are retained when adding content.'
    )
    tp2, count = re.subn(rb'(?m)^VERSION ~' + re.escape(PARENT.encode()) + rb'~$',
                         f'VERSION ~{VERSION}~'.encode(), base.read(TP2))
    require(count == 1, 'Unexpected parent TP2 version')
    build.update(version=VERSION, source_archive_sha256=parent_sha, validated_in_game=False,
                 installer_choices={'options': len(menu['options']), 'sha256': sha_bytes(options)})
    documents = ('README_FR.md', 'README_EN.md', 'CHANGELOG.md')
    metadata = {name: (RELEASE / name).read_bytes().replace(b'\r\n', b'\n') for name in documents}
    for name in ('Install-BG2HD.ps1', 'bg2hd-install-selection.ps1'):
        member = f'bg2hd/tools/{name}'
        metadata[member] = (RELEASE / member).read_bytes().replace(b'\r\n', b'\n')
    metadata.update({
        f'{MOD}{OPTIONS}': options,
        f'{MOD}release.json': json_bytes(release),
        TP2: tp2,
        'BUILD-STATUS.txt': f'BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Game lifecycle pending.\n'.encode(),
    })
    return metadata, set()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--stage', type=Path)
    parser.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    recorded = json.loads((RELEASE / f'manifests/local-archive-alpha.18.json').read_bytes())['files']
    parent_sha = next(row['source_sha256'] for row in recorded if row['path'].endswith('.zip'))
    require(args.source.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper() == parent_sha,
            'Expected the recorded alpha.18 archive')

    def projection(base, build):
        metadata, removed = project(base, build, parent_sha)
        if args.stage:
            for name, data in metadata.items():
                target = args.stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        return metadata, removed

    repack(args.source, args.output, project=projection,
           renderer_update=lambda _base, _build, _metadata: None, plan=args.plan)


if __name__ == '__main__':
    main()
