"""Build 1.0.0 r4 from the r3 ZIP: three mod-compatibility lots (EE Fixpack, LeUI, Ascension).

Clean installation only: nothing has been published since the alpha, no r3 -> r4 update path.
Every other functional member of r3 is carried over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import prepare_final_r2_area_x2 as r2
import project_ascension_spsumgte
import project_leui_interface
import project_oh5000_fixpack
from build_volume_candidate import BUILD, CHECKS, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive


VERSION, PARENT, REVISION = '1.0.0', 'r3', 'r4'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{r2.NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{PARENT}-area-animations-x2-splash.json'
LOTS = (project_oh5000_fixpack, project_leui_interface, project_ascension_spsumgte)
ADDED = {'bg2hd/tools/oh5000-fixpack.tph', 'bg2hd/tools/leui-interface.tph'}
KNOWN = '''
## Autres mods

- Installer avant BG2 HD : EE Fixpack. Installer après BG2 HD : BGGO (l’ordre inverse plante).
- Item Revisions v4 bêta 10 : avec ses boucliers, le personnage passe par moments de la HD à
  l’image d’origine et le dessin du bouclier change. Défaut visuel assumé.
'''


def repin(node, parent, metadata, member):
    """The lots change this manifest; another one pins its hash."""
    old, new = sha_bytes(parent.read(member)), sha_bytes(metadata[member])
    require(old != new and project_ascension_spsumgte.replace_hash(node, old, new) == 1, f'Unexpected pin: {member}')


def projection(parent, parent_digest):
    expected, metadata = checksums(parent), {}
    candidates = [lot.project(parent, metadata) for lot in LOTS]
    added = set(metadata) - set(parent.namelist())
    require(added == {candidate['member'] for candidate in candidates[:2]} == ADDED, f'Unexpected new members: {added}')

    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['package_kind']) == (VERSION, PARENT, r2.KIND), 'Unexpected parent')
    repin(build, parent, metadata, MOD + 'content.json')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata[BUILD] = json_bytes(build)
    runtime = json.loads(metadata[RUNTIME])
    repin(runtime, parent, metadata, MOD + 'release-reconciliation.json')
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)
    member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(parent.read(member))
    opening['package'].update(revision=REVISION)
    metadata[member] = json_bytes(opening)

    for member, old in (('README_FR.md', 'version 1.0.0 r3 est'), ('README_EN.md', 'Version 1.0.0 r3 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r3'), ('BUILD-STATUS.txt', '1.0.0 r3')):
        metadata[member] = r2.replace(parent.read(member), old, old.replace('r3', 'r4'))
    newline = '\r\n' if b'\r\n' in metadata['KNOWN_ISSUES.md'] else '\n'
    metadata['KNOWN_ISSUES.md'] += KNOWN.replace('\n', newline).encode('utf-8')
    metadata['CHANGELOG.md'] = r2.replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r4 (animations de décor x2, splash)

- EE Fixpack installé avant BG2 HD : la carte du Cœur Radieux (OH5000) n’est plus brouillée.
- LeUI : son interface est conservée dans les deux ordres d’installation, et relancer l’installateur BG2 HD ne bloque plus.
- Ascension peut maintenant s’installer après BG2 HD.
- Sans ces mods, l’image du jeu est identique à la r3.
''')
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    return build, expected, metadata


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r3 size differs')
    return receipt, source


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        _, expected, metadata = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Final archive checksums differ from the projection')
        require(sorted(output.namelist()) == sorted(set(expected) | {CHECKS}), 'Final archive member inventory differs')
        for member, data in metadata.items():
            require(output.read(member) == data, f'Final member differs: {member}')
        require(set(parent.namelist()) <= set(output.namelist()), 'A parent member is missing')
        changed = {i.filename for i in output.infolist()
                   if i.filename not in parent.NameToInfo or i.CRC != parent.NameToInfo[i.filename].CRC}
        require(changed == set(metadata) | {CHECKS}, f'Unexpected changes: {changed ^ (set(metadata) | {CHECKS})}')
    print('FINAL_R4_AREA_X2_SPLASH=PASSED', flush=True)


def plan():
    receipt, source = parent_inputs()
    with ZipFile(source) as parent:
        _, expected, metadata = projection(parent, receipt['archive']['sha256'])
        names = set(parent.namelist())
        for member in sorted(metadata):
            state = 'A' if member not in names else '=' if parent.read(member) == metadata[member] else 'M'
            print(state, member, len(metadata[member]))
        print(f'{len(expected) + 1} final members')


def package():
    receipt, source = parent_inputs()
    partial, sidecar = OUTPUT.with_suffix('.partial.zip'), OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r4 artifacts')
    require(sha(source) == receipt['archive']['sha256'], 'Parent r3 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, receipt['archive']['sha256'])
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r4_area_x2.py',
                  integrated_lots=[lot.CANDIDATE.relative_to(ROOT).as_posix() for lot in LOTS],
                  fix='Mod compatibility: OH5000 with EE Fixpack, LeUI interface images, Ascension after BG2 HD',
                  archive=dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                               sha256=digest, members=len(expected) + 1, content_entries=build['content_entries']))
    partial.rename(OUTPUT)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {OUTPUT.name}\n')
    with RECEIPT.open('xb') as stream:
        stream.write(json_bytes(record))
    print(f'{OUTPUT} - {digest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--plan', action='store_true')
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    elif args.plan:
        plan()
    else:
        package()
