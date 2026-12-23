"""Build the 1.0.0 r1 compatibility baseline from r15 and the pinned r16 v4 delta."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, MOD, ROOT, RELEASE, TP2, checksums, json_bytes, require, sha, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, SELECT, OPTIONS, compile_gui
from prepare_beta2_r6 import RUNTIME, write_archive
import prepare_beta2_r16_area_x2 as r16
from project_nexus_final_r1 import GROUP_INVENTORY, SOURCE_INVENTORY, project_animations, project_weidu


VERSION, REVISION = '1.0.0', 'r1'
KIND = 'local-final-not-public'
OUTPUT = RELEASE / f'dist-local/{VERSION}/BG2HD-{VERSION}-windows-local-{REVISION}-area-animations-x2-splash.zip'
RECEIPT = RELEASE / f'manifests/local-archive-{VERSION}-{REVISION}-area-animations-x2-splash.json'
REPORTER = 'bg2hd/options/BG2HD-BetaReport.exe'
REMOVED = {REPORTER, 'BETA-TEST.txt'}
GUI, UNINSTALL_GUI = 'Install-BG2HD-GUI.exe', 'Uninstall-BG2HD-GUI.exe'


def replace_once(data, old, new):
    require(data.count(old) == 1, f'Expected one occurrence of {old!r}')
    return data.replace(old, new)


def final_projection(parent, receipt, *, workdir, binaries=None):
    building = binaries is None
    parent_digest = receipt['archive']['sha256']
    build, expected, metadata = r16.projection(parent, parent_digest)
    candidate = r16.plan(receipt, parent, build, expected, metadata)
    require(candidate == r16.load(r16.CANDIDATE), 'Accepted four-lot delta differs from r16 v4')

    build.update(version=VERSION, revision=REVISION, package_kind=KIND)
    del build['beta_reporter']
    tp2 = replace_once(metadata[TP2], b'VERSION ~0.1.0-beta.2~', b'VERSION ~1.0.0~')
    reporter_copy = f'  COPY ~{REPORTER}~ ~BG2HD-BetaReport.exe~'.encode('ascii')
    metadata[TP2] = replace_once(tp2, reporter_copy + b'\n', b'')

    runtime = json.loads(metadata[RUNTIME])
    # The reporter's former integrity contract also checks the Core binaries and
    # must continue to protect install, repair and upgrade after reporter removal.
    core = runtime.pop('beta_reporter')
    del core['core_files']['BG2HD-BetaReport.exe']
    require(core['core_files']['InfinityEngine-Enhancer.dll'] == r16.RENDERER_SHA, 'Core DLL pin differs')
    runtime['core_integrity'] = core
    runtime['renderer']['reproducible_source_build']['build_status'] = f'{VERSION} {REVISION}, Steam lifecycle pending.'
    metadata[RUNTIME] = json_bytes(runtime)

    opening_member = MOD + 'map-opening-release-candidate.json'
    opening = json.loads(metadata[opening_member])
    opening['package'].update(version=VERSION, revision=REVISION)
    metadata[opening_member] = json_bytes(opening)

    backend = parent.read(INSTALLER)
    require(backend.count(b'$runtime.beta_reporter') == 6, 'Unexpected Core integrity checks in parent installer')
    metadata[INSTALLER] = backend.replace(b'$runtime.beta_reporter', b'$runtime.core_integrity').replace(b'Core beta', b'Core')

    # Both GUI entry points embed the backend. Reuse the parent selection data,
    # visuals and locales and verify their exact embedded bytes after compilation.
    if binaries is None:
        require(workdir is not None, 'GUI compilation requires a work directory')
        binaries = (compile_gui(parent, metadata, workdir),
                    compile_gui(parent, metadata, workdir, uninstaller=True))
    for member, field, binary in zip((GUI, UNINSTALL_GUI), ('visual_installer', 'visual_uninstaller'), binaries):
        resources = [metadata[INSTALLER], parent.read(SELECT), parent.read(OPTIONS),
                     parent.read('bg2hd/tools/bg2hd-locales.txt')]
        icon = (RELEASE / 'bootstrap/BG2HD.ico').read_bytes()
        banner, = (ROOT / 'visuels/bannieres/sans-titre-ni-logo').glob('*-1080p-REF.png')
        parent_gui = parent.read(member)
        require(icon in parent_gui and banner.read_bytes() in parent_gui, 'Parent GUI art differs from current references')
        require(all(resource in binary for resource in (*resources, icon, banner.read_bytes())),
                f'{member} is missing the exact final installer resources')
        metadata[member] = binary
        build[field] = dict(bytes=len(binary), sha256=sha_bytes(binary))

    release_member = MOD + 'release.json'
    release = json.loads(parent.read(release_member))
    release.update(version=VERSION)
    scope = release['content_scope']
    scope.pop('beta_feedback')
    scope['sprites'] = ('331 HD creature animation IDs, xBR x2, 30 fps poses and native-pose recalage; '
                        'QPC synchronization at 60 FPS. Separate paperdoll component retained from r15.')
    scope['ui'] += ' Character creation: 12 BAM, 89 SeedVR2 7B x4 images and MOS7077 atlas.'
    scope['startup'] += ' Fixed 60 FPS presentation and 30 Hz simulation, without beta feedback overlay.'
    scope['map_script_reinstall'] = 'AR2100, AR1504, AR1512 and AR3021 patches accept native and previously patched scripts.'
    scope['water_compatibility'] = 'PC-pro validated fpSEAM/fpTone pair, globally applied.'
    scope['animations'] = '234 areas: 233 native grouped x2 archives and AR0516 loose frames; shared ZIP removed.'
    for member in (GROUP_INVENTORY, SOURCE_INVENTORY):
        candidate_path = member.removeprefix('bg2hd/')
        if candidate_path not in release['manifest_files']:
            release['manifest_files'].append(candidate_path)
    metadata[release_member] = json_bytes(release)

    metadata['CHANGELOG.md'] = replace_once(metadata['CHANGELOG.md'],
        b'## 0.1.0-beta.2 r16 (animations de d\xc3\xa9cor x2, splash)',
        b'## 1.0.0 r1 (animations de d\xc3\xa9cor x2, splash)\n\n- Passage en version d\xc3\xa9finitive locale, retrait du bandeau et du rapporteur b\xc3\xaata.\n- Packaging Nexus : sources WeiDU extraites et archives de d\xc3\xa9cor group\xc3\xa9es par zone, avec d\xc3\xa9duplication.')
    metadata['BUILD-STATUS.txt'] = (f'BG2 HD Visual Project {VERSION} {REVISION} - x2 area animations, splash\n'
                                    'LOCAL FINAL VERSION. Steam clean installation lifecycle pending.\n').encode('ascii')
    for name in ('README_FR.md', 'README_EN.md'):
        data = parent.read(name).replace(b'(manifests/release.json)', b'(bg2hd/manifests/release.json)')
        if name == 'README_FR.md':
            data = replace_once(data, b'version actuelle est une alpha locale non publiable.',
                                b'version 1.0.0 r1 est la base locale de compatibilit\xc3\xa9. Installation Steam propre \xc3\xa0 qualifier.')
        else:
            data = replace_once(data, b'The current build is a blocked local alpha.',
                                b'Version 1.0.0 r1 is the local compatibility baseline. Clean Steam installation testing is pending.')
        metadata[name] = data
    issues = parent.read('KNOWN_ISSUES.md')
    metadata['KNOWN_ISSUES.md'] = replace_once(issues, b'# Known issues \xe2\x80\x94 alpha locale BG2 HD',
                                               b'# Known issues \xe2\x80\x94 BG2 HD 1.0.0 r1')

    files, removed_animations = project_animations(parent, build, metadata, workdir, save_groups=building)
    removed_sources = project_weidu(parent, metadata)
    removed = REMOVED | removed_animations | removed_sources
    require(removed <= set(expected), 'Missing removed members in parent')
    for member in removed:
        del expected[member]
    metadata[BUILD] = json_bytes(build)
    expected.update({member: sha_bytes(data) for member, data in metadata.items()})
    expected.update({member: digest for member, (_, digest) in files.items()})
    require(expected[DLL] == r16.RENDERER_SHA and REPORTER not in expected, 'Final runtime contract differs')
    return build, expected, metadata, files


def verify(path):
    receipt, source = r16.parent_inputs()
    with TemporaryDirectory(prefix='bg2hd-r1-verify-', dir=OUTPUT.parent) as workdir, ZipFile(source) as parent, ZipFile(path) as output:
        build, expected, metadata, _ = final_projection(parent, receipt, workdir=Path(workdir),
            binaries=(output.read(GUI), output.read(UNINSTALL_GUI)))
        require(checksums(output) == expected, 'Final archive checksums differ from the projection')
        require(set(output.namelist()) == set(expected) | {CHECKS} and len(output.namelist()) == len(expected) + 1,
                'Final archive member inventory differs')
        for member, data in metadata.items():
            require(output.read(member) == data, f'Final member differs: {member}')
    print('FINAL_R1_AREA_X2_SPLASH=PASSED', flush=True)


def package():
    receipt, source = r16.parent_inputs()
    partial, sidecar = OUTPUT.with_suffix('.partial.zip'), OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, sidecar, RECEIPT)), 'Preserve existing r1 artifacts')
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    print('Vérification SHA-256 du parent r15', flush=True)
    require(sha(source) == receipt['archive']['sha256'], 'Parent r15 SHA-256 differs')
    with TemporaryDirectory(prefix='bg2hd-final-r1-', dir=OUTPUT.parent) as workdir, ZipFile(source) as parent:
        build, expected, metadata, files = final_projection(parent, receipt, workdir=Path(workdir))
        print(f'{len(metadata)} membres projetés ; {len(expected) + 1} membres finaux', flush=True)
        write_archive(parent, partial, expected, metadata, files)

    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    print('Calcul du SHA-256 r1', flush=True)
    digest = sha(partial)
    record = dict(receipt, version=VERSION, revision=REVISION, package_kind=KIND,
                  parent=dict(version=r16.VERSION, revision=r16.PARENT, sha256=receipt['archive']['sha256']),
                  parent_archive_sha256=receipt['archive']['sha256'],
                  builder='tools/prepare_final_r1_area_x2.py', candidate=r16.CANDIDATE.relative_to(RELEASE).as_posix(),
                  renderer_sha256=r16.RENDERER_SHA, renderer_dll_sha256=r16.RENDERER_SHA,
                  installer_gui=build['visual_installer'],
                  uninstaller_gui=dict(build['visual_uninstaller'], locales=receipt['uninstaller_gui']['locales']),
                  fix='Four accepted r16 v4 lots over r15; final numbering, beta feedback removed, extracted WeiDU source and deduplicated grouped area animations',
                  nexus_packaging=dict(grouped_inventory=GROUP_INVENTORY, weidu_source_inventory=SOURCE_INVENTORY,
                                       nested_archives=0, converted_areas=229, converted_frames=18131),
                  qualification=dict(packaged_payload='Phase 6B verified', packaged_steam_lifecycle='pending',
                                     public_distribution='blocked'),
                  archive=dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                               sha256=digest, members=len(expected)+1, content_entries=build['content_entries']))
    for field in ('beta_reporter', 'beta_final_local'):
        record.pop(field, None)
    partial.rename(OUTPUT)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {OUTPUT.name}\n')
    with RECEIPT.open('xb') as stream:
        stream.write(json_bytes(record))
    print(f'{OUTPUT} — {digest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--build', action='store_true')
    mode.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        package()
