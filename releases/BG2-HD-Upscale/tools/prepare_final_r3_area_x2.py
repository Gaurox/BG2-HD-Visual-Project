"""Build 1.0.0 r3 from the r2 ZIP: accept the WeiDU.log written by WeiDU 251 for EEex.

WeiDU 251 logs `EEEX\\EEEX.TP2`, WeiDU 249 logged `EEEX/EEEX.TP2`. Changed: two packaged scripts, the
GUI that pins them, and BG2HD-ContentWorker.ps1 (header, no Base64 comparison); every other functional member of r2 is carried over byte for byte.
"""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

import prepare_final_r2_area_x2 as r2
from build_volume_candidate import BUILD, CHECKS, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import RUNTIME, write_archive


VERSION, PARENT, REVISION = '1.0.0', 'r2', 'r3'
OUTPUT = RELEASE / f'dist-local/{VERSION}/{r2.NAME.format(VERSION, REVISION)}.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
PARENT_RECEIPT = r2.RECEIPT
INPUT = RELEASE / 'release-inputs/installer-1.0.0-r3'
GUI_SHA = '825422E9CA532568AD500B79BE233E03EFA8C41D788B2C77258A71D8C3E0BBFB'
WORKER = r2.OPTIONS + 'BG2HD-ContentWorker.ps1'
WORKER_SHA = '9C20F994C10B05920204443D6A990B6D448A32FD687E3613C502C7C87DE4F104'
TOOLS = {
    'bg2hd/tools/Install-BG2HD.ps1': '48F319FCADF02C9CAF5B71B79520897845B859035D704365C60B5E6938B99EE4',
    'bg2hd/tools/bg2hd-steam.ps1': '23C65C7F3CC9E16ED2DF93A0DD1729A658CBFEC91E6EE7852E839F7B851AFAF9',
}


def projection(parent, parent_digest):
    expected, metadata = checksums(parent), {}
    for path in sorted((INPUT / 'gui/package/bg2hd/tools').iterdir()):
        member, data = f'bg2hd/tools/{path.name}', path.read_bytes()
        if parent.read(member) != data:
            require(sha_bytes(data) == TOOLS.get(member), f'Unexpected packaged tool change: {member}')
            metadata[member] = data
    require(set(metadata) == set(TOOLS), 'Missing packaged tool change')
    gui = (INPUT / 'gui/out/Install-BG2HD-GUI.exe').read_bytes()
    require(sha_bytes(gui) == GUI_SHA, 'Frozen GUI differs')
    metadata[r2.GUI] = metadata[r2.UNINSTALL_GUI] = gui
    lines = (INPUT / 'gui/scripts.sha256').read_text('ascii').split()
    for digest, name in zip(lines[::2], lines[1::2]):
        member = f'bg2hd/tools/{name}'
        data = metadata[member] if member in metadata else parent.read(member)
        require(sha_bytes(data) == digest and digest.encode() in gui, f'GUI would refuse the packaged script: {member}')

    worker = (INPUT / 'options/BG2HD-ContentWorker.ps1').read_bytes()
    require(sha_bytes(worker) == WORKER_SHA, 'Frozen content worker differs')
    metadata[WORKER] = worker

    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['package_kind']) == (VERSION, PARENT, r2.KIND), 'Unexpected parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False,
                 visual_installer=r2.row(gui), visual_uninstaller=r2.row(gui))
    pin, = [entry for entry in build['game_options'] if entry['path'] == WORKER]
    pin.update(r2.row(worker))
    metadata[BUILD] = json_bytes(build)
    runtime = json.loads(parent.read(RUNTIME))
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)
    member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(parent.read(member))
    opening['package'].update(revision=REVISION)
    metadata[member] = json_bytes(opening)
    member = MOD + 'interface-installation-release-candidate.json'
    interface = json.loads(parent.read(member))
    base = (INPUT / 'gui').relative_to(ROOT).as_posix()
    interface['visual_installer'].update(builder=f'{base}/build.ps1', sources=[f'{base}/{name}' for name in
        ('Install-BG2HD-GUI.cs', 'BG2HDGuiBackend.cs', 'BG2HDLocalization.cs', 'AssemblyInfo.cs')], **r2.row(gui))
    interface['visual_uninstaller'].update(
        builder=f'{base}/build.ps1 (same binary, mode selected by file name)', **r2.row(gui))
    entry, = [e for e in interface['game_options']['files'] if e['package']['path'] == WORKER]
    entry.update(source=(INPUT / 'options/BG2HD-ContentWorker.ps1').relative_to(ROOT).as_posix(),
                 source_sha256_lf=sha_bytes(worker.replace(b'\r\n', b'\n')))
    entry['package'].update(r2.row(worker))
    metadata[member] = json_bytes(interface)

    for member, old in (('README_FR.md', 'version 1.0.0 r2 est'), ('README_EN.md', 'Version 1.0.0 r2 is'),
                        ('KNOWN_ISSUES.md', 'BG2 HD 1.0.0 r2'), ('BUILD-STATUS.txt', '1.0.0 r2')):
        metadata[member] = r2.replace(parent.read(member), old, old.replace('r2', 'r3'))
    metadata['CHANGELOG.md'] = r2.replace(parent.read('CHANGELOG.md'), '# Changelog\n', '''# Changelog

## 1.0.0 r3 (animations de décor x2, splash)

- Correction d’un blocage de la r2 : EEex, pourtant bien installé, était déclaré « installation partielle » et l’installation s’arrêtait.
- Script d’activation des cinématiques réécrit sur un point sans effet visible, pour lever un faux positif Microsoft.
- Contenu du jeu identique aux r1 et r2.
''')
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    return build, expected, metadata


def parent_inputs():
    receipt = json.loads(PARENT_RECEIPT.read_bytes())
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent r2 size differs')
    return receipt, source


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        _, expected, metadata = projection(parent, receipt['archive']['sha256'])
        require(checksums(output) == expected, 'Final archive checksums differ from the projection')
        require(sorted(output.namelist()) == sorted(set(expected) | {CHECKS}), 'Final archive member inventory differs')
        for member, data in metadata.items():
            require(output.read(member) == data, f'Final member differs: {member}')
        changed = {i.filename for i in output.infolist() if i.CRC != parent.NameToInfo[i.filename].CRC}
        require(changed == set(metadata) | {CHECKS}, f'Unexpected changes: {changed ^ (set(metadata) | {CHECKS})}')
    print('FINAL_R3_AREA_X2_SPLASH=PASSED', flush=True)


def plan():
    receipt, source = parent_inputs()
    with ZipFile(source) as parent:
        _, expected, metadata = projection(parent, receipt['archive']['sha256'])
        for member in sorted(metadata):
            print('=' if parent.read(member) == metadata[member] else 'M', member, len(metadata[member]))
        print(f'{len(expected) + 1} final members')


def package():
    receipt, source = parent_inputs()
    partial, sidecar = OUTPUT.with_suffix('.partial.zip'), OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r3 artifacts')
    require(sha(source) == receipt['archive']['sha256'], 'Parent r2 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, receipt['archive']['sha256'])
        write_archive(parent, partial, expected, metadata, {})
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    replaced = dict(receipt['replaced_inputs'], **{r2.GUI: GUI_SHA, r2.UNINSTALL_GUI: GUI_SHA}, **TOOLS, **{WORKER: WORKER_SHA})
    record = dict(receipt, revision=REVISION,
                  parent=dict(version=VERSION, revision=PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'], builder='tools/prepare_final_r3_area_x2.py',
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  replaced_inputs=replaced,
                  fix='Accept both WeiDU.log path separators for EEex (WeiDU 251 writes a backslash); clean BG2HD-ContentWorker.ps1; game payload unchanged',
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
