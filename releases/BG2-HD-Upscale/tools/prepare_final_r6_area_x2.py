"""Build 1.0.0 r6 from the r5 ZIP: BG2 HD accepts EET (Enhanced Edition Trilogy).

Changed: the TP2, three installer scripts, the GUI and the notices; every other member of r5 is carried
over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import prepare_final_r2_area_x2 as r2
import project_eet_compatibility as lot
from build_volume_candidate import BUILD, CHECKS, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive


VERSION, PARENT, REVISION = '1.0.0', 'r5', 'r6'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{r2.NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{PARENT}-area-animations-x2-splash.json'


def projection(parent, parent_digest):
    expected, metadata = checksums(parent), {}
    lot.project(parent, metadata)
    require(set(metadata) <= set(parent.namelist()), 'Unexpected new members')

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

    for member, old in (('README_FR.md', 'version 1.0.0 r5 est'), ('README_EN.md', 'Version 1.0.0 r5 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r5'), ('BUILD-STATUS.txt', '1.0.0 r5')):
        metadata[member] = r2.replace(parent.read(member), old, old.replace('r5', 'r6'))
    metadata['README_FR.md'] = r2.replace(metadata['README_FR.md'], '- BG2EE Steam 2.7.3.0, Windows x64 ;', '''- BG2EE Steam 2.7.3.0, Windows x64 ;
- EET (Enhanced Edition Trilogy) 15.0 accepté, dans cet ordre : EET, autres mods, EET_end, EEex, BG2 HD ;''')
    metadata['README_EN.md'] = r2.replace(metadata['README_EN.md'], '- Steam BG2EE 2.7.3.0 on Windows x64;', '''- Steam BG2EE 2.7.3.0 on Windows x64;
- EET (Enhanced Edition Trilogy) 15.0 is accepted, in this order: EET, other mods, EET_end, EEex, BG2 HD;''')
    metadata['KNOWN_ISSUES.md'] = r2.replace(metadata['KNOWN_ISSUES.md'], '## Autres mods\n', '''## EET (Enhanced Edition Trilogy)

- Ordre : EET, autres mods, EET_end, EEex, BG2 HD.
- Les cartes de BG1 et de Siege of Dragonspear gardent leur image d’origine. Le menu de titre, la carte
  du monde et les écrans de chapitre d’EET sont conservés.
- Pour retirer BG2 HD, choisir de conserver EEex. Le retour vanilla complet n’a pas été essayé avec EET.
- Non essayés : autres mods ajoutés à EET, passage d’une campagne à l’autre, installation d’EEex par BG2 HD.

## Autres mods
''')
    metadata['CHANGELOG.md'] = r2.replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r6 (animations de décor x2, splash)

- EET (Enhanced Edition Trilogy) est accepté. Sa carte du monde, ses titres et ses écrans de chapitre sont conservés.
- Les noms des composants s’affichent dans la langue du jeu ; ils pouvaient s’installer en anglais.
- Sans EET, l’image du jeu est identique à la r5.
''')
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    return build, expected, metadata


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r5 size differs')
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
    print('FINAL_R6_AREA_X2_SPLASH=PASSED', flush=True)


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
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r6 artifacts')
    require(sha(source) == receipt['archive']['sha256'], 'Parent r5 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, receipt['archive']['sha256'])
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    changed = json.loads(lot.CANDIDATE.read_bytes())
    replaced = dict(receipt['replaced_inputs'], **{r2.GUI: changed['gui'], r2.UNINSTALL_GUI: changed['gui']}, **changed['tools'])
    record = dict(receipt, revision=REVISION,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r6_area_x2.py',
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  replaced_inputs=replaced, integrated_lots=[lot.CANDIDATE.relative_to(ROOT).as_posix()],
                  fix='EET accepted with its own images, film shader and profile; payload unchanged',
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
