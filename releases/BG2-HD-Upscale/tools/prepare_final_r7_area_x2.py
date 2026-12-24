"""Build 1.0.0 r7 from the r6 ZIP: custom AR2300 cascades, the larger world map of a mod is kept,
the terrain and water shaders are plain ASCII, the interface and sprite shaders are valid GLSL 1.10,
and the installer asks Windows for the high-performance graphics chip.

Changed: the AR2300 payload, five shaders, the TP2, one installer script, the GUI, the manifests that pin them and the notices; every other member of r6
is carried over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import prepare_final_r2_area_x2 as r2
import project_ar2300_cascades as cascades
import project_gpu_preference as gpu
import project_shader_ascii as shaders
import project_shader_glsl110 as glsl110
import project_worldmap_mod as worldmap
from build_volume_candidate import BUILD, CHECKS, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive


VERSION, PARENT, REVISION = '1.0.0', 'r6', 'r7'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{r2.NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{PARENT}-area-animations-x2-splash.json'


def projection(parent, parent_digest):
    expected, metadata = checksums(parent), {}
    files = cascades.project(parent, metadata)
    worldmap.project(parent, metadata)
    shaders.project(parent, metadata)
    glsl110.project(parent, metadata)
    gpu.project(parent, metadata)
    names = set(parent.namelist())
    require(set(metadata) <= names and not set(metadata) & set(files), 'Unexpected metadata members')
    require(len(set(files) - names) == 4, 'Unexpected new payload')

    build = json.loads(metadata[BUILD])
    require((build['version'], build['revision'], build['package_kind']) == (VERSION, PARENT, r2.KIND), 'Unexpected parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata[BUILD] = json_bytes(build)
    runtime = json.loads(metadata[RUNTIME])
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)
    member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(metadata.get(member) or parent.read(member))
    opening['package'].update(revision=REVISION)
    metadata[member] = json_bytes(opening)

    for member, old in (('README_FR.md', 'version 1.0.0 r6 est'), ('README_EN.md', 'Version 1.0.0 r6 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r6'), ('BUILD-STATUS.txt', '1.0.0 r6')):
        metadata[member] = r2.replace(parent.read(member), old, old.replace('r6', 'r7'))
    metadata['KNOWN_ISSUES.md'] = r2.replace(metadata['KNOWN_ISSUES.md'], '## Autres mods\n', '''## Puce graphique Intel

- Le terrain peut s’afficher découpé en rectangles. Sur un portable qui a aussi une carte NVIDIA ou AMD,
  l’installeur demande à Windows de l’utiliser, sauf si un choix existe déjà pour `BaldurReal.exe`. Réglage à la
  main : Paramètres Windows, Affichage, Graphiques, `BaldurReal.exe`, « Hautes performances ».
- Avec une puce Intel seule, aucune solution connue.

## Autres mods

- BP-BGT Worldmap : sa grande carte du monde est conservée, dans les deux ordres d’installation ; elle n’est
  pas en HD. Dans une partie commencée avant ce mod, les icônes sont mal placées : commencer une nouvelle partie.
''')
    metadata['CHANGELOG.md'] = r2.replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r7 (animations de décor x2, splash)

- AR2300 : les deux cascades sont refaites en HD.
- La grande carte du monde d’un mod installé avant BG2 HD (BP-BGT Worldmap) n’est plus recouverte.
- Shaders du terrain et de l’eau : caractères spéciaux retirés des commentaires.
- Shaders de l’interface et des personnages : écriture corrigée, que certains pilotes graphiques refusaient
  (interface blanchâtre, personnages invisibles).
- Portables à deux puces graphiques : l’installeur demande à Windows la plus rapide pour le jeu. Sur la puce Intel,
  le terrain pouvait s’afficher découpé en rectangles. Le retrait de BG2 HD enlève ce réglage.
''')
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    expected.update({member: digest for member, (_, digest) in files.items()})
    shaders.require_ascii(lambda name: metadata[name] if name in metadata else parent.read(name), set(expected) - set(files))
    return build, expected, metadata, files


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r6 size differs')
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
    print('FINAL_R7_AREA_X2_SPLASH=PASSED', flush=True)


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
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r7 artifacts')
    require(sha(source) == receipt['archive']['sha256'], 'Parent r6 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, files = projection(parent, receipt['archive']['sha256'])
        write_archive(parent, partial, expected, metadata, files)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    replaced = dict(receipt['replaced_inputs'], **{member: digest for member, (_, digest) in files.items()})
    record = dict(receipt, revision=REVISION,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r7_area_x2.py',
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  replaced_inputs=replaced, integrated_lots=[lot.CANDIDATE.relative_to(ROOT).as_posix()
                                                              for lot in (cascades, worldmap, shaders, glsl110, gpu)],
                  fix='Custom AR2300 cascades; larger world map of a mod kept; ASCII and GLSL 1.10 shaders; '
                      'high-performance graphics chip requested',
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
