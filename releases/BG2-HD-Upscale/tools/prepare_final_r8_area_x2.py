"""Build 1.0.0 r8 from the r7 ZIP: removing BG2 HD keeps the mods installed after it intact, and a removal stopped halfway
can be finished.

Changed: three installer scripts, the GUI, the manifests that pin them and the notices; every other member of r7
is carried over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import prepare_final_r2_area_x2 as r2
import project_shader_ascii as shaders
import project_uninstall_later_mods as uninstall
from build_volume_candidate import BUILD, CHECKS, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive


VERSION, PARENT, REVISION = '1.0.0', 'r7', 'r8'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{r2.NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{PARENT}-area-animations-x2-splash.json'


def projection(parent, parent_digest):
    expected, metadata = checksums(parent), {}
    uninstall.project(parent, metadata)
    files = {}
    require(set(metadata) <= set(parent.namelist()), 'Unexpected metadata members')

    build = json.loads(metadata[BUILD])
    require((build['version'], build['revision'], build['package_kind']) == (VERSION, PARENT, r2.KIND), 'Unexpected parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata[BUILD] = json_bytes(build)
    runtime = json.loads(parent.read(RUNTIME))
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)
    member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(parent.read(member))
    opening['package'].update(revision=REVISION)
    metadata[member] = json_bytes(opening)

    for member, old in (('README_FR.md', 'version 1.0.0 r7 est'), ('README_EN.md', 'Version 1.0.0 r7 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r7'), ('BUILD-STATUS.txt', '1.0.0 r7')):
        metadata[member] = r2.replace(parent.read(member), old, old.replace('r7', 'r8'))
    metadata['KNOWN_ISSUES.md'] = r2.replace(metadata['KNOWN_ISSUES.md'], '## Autres mods\n', '''## Autres mods

- Si BG2 HD a été retiré avec la 1.0.0 r7 ou une version antérieure, les dialogues d’un mod installé après lui
  (Ascension) peuvent être abîmés : réinstaller ce mod.
''')
    metadata['CHANGELOG.md'] = r2.replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r8 (animations de décor x2, splash)

- Le retrait de BG2 HD n’abîme plus les dialogues d’un mod installé après lui, comme Ascension.
- Un retour au jeu d’origine interrompu peut être terminé avec le désinstalleur, ou BG2 HD réinstallé par-dessus.
- Le retrait aboutit aussi quand le composant principal de BG2 HD a été perdu en retirant un autre mod.
- Aucun changement dans le jeu.
''')
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    expected.update({member: digest for member, (_, digest) in files.items()})
    shaders.require_ascii(lambda name: metadata[name] if name in metadata else parent.read(name), set(expected) - set(files))
    return build, expected, metadata, files


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r7 size differs')
    return receipt, source


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        _, expected, metadata, files = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Final archive checksums differ from the projection')
        require(sorted(output.namelist()) == sorted(set(expected) | {CHECKS}), 'Final archive member inventory differs')
        for member, data in metadata.items():
            require(output.read(member) == data, f'Final member differs: {member}')
        for member, (_, digest) in files.items():
            require(sha_bytes(output.read(member)) == digest, f'Final payload differs: {member}')
        require(set(parent.namelist()) <= set(output.namelist()), 'A parent member is missing')
        changed = {i.filename for i in output.infolist()
                   if i.filename not in parent.NameToInfo or i.CRC != parent.NameToInfo[i.filename].CRC}
        same = {member for member in metadata if member in parent.NameToInfo and parent.read(member) == metadata[member]}
        wanted = set(metadata) - same | set(files) | {CHECKS}
        require(changed == wanted, f'Unexpected changes: {changed ^ wanted}')
    print('FINAL_R8_AREA_X2_SPLASH=PASSED', flush=True)


def plan():
    receipt, source = parent_inputs()
    with ZipFile(source) as parent:
        _, expected, metadata, files = projection(parent, receipt['archive']['sha256'])
        names = set(parent.namelist())
        for member in sorted(metadata):
            state = 'A' if member not in names else '=' if parent.read(member) == metadata[member] else 'M'
            print(state, member, len(metadata[member]))
        for member, (path, _) in sorted(files.items()):
            print('A' if member not in names else 'M', member, path.stat().st_size)
        print(f'{len(expected) + 1} final members')


def package():
    receipt, source = parent_inputs()
    partial, sidecar = OUTPUT.with_suffix('.partial.zip'), OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r8 artifacts')
    require(sha(source) == receipt['archive']['sha256'], 'Parent r7 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, files = projection(parent, receipt['archive']['sha256'])
        write_archive(parent, partial, expected, metadata, files)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    replaced = dict(receipt['replaced_inputs'], **{member: digest for member, (_, digest) in files.items()})
    record = dict(receipt, revision=REVISION,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r8_area_x2.py',
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  replaced_inputs=replaced, integrated_lots=[uninstall.CANDIDATE.relative_to(ROOT).as_posix()],
                  fix='Removal of BG2 HD keeps later mods intact; an unfinished removal can be completed or reinstalled over',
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
