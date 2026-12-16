"""Build beta.2 r12 x2 splash from the retained r11 x2 splash archive.

Delta over r11 x2 splash (feabc2d4d, Defender Bearfoos.B!ml hardening):
- renderer rebuilt from current sources (tools/Build-BG2HDBeta2R12Renderer.ps1): beta reporter launched without
  CREATE_SUSPENDED; with the splash, the startup shell sets the game icons/taskbar identity in-process;
- BG2HD-Splash.exe hardened (VERSIONINFO + manifest, no redirected handles, no cross-process decoration), frozen as
  release-inputs/startup/beta.2-r12/BG2HD-Splash.exe (the binary tested on Steam dev 2026-12-16);
- bg2hd-steam.ps1: Publish-Splash sets LogFile=InfinityLoader-startup.log (runtime startup_splash.loader_log),
  uninstall clears it; r11 banner mode kept.
GUI, content and every other member are transferred from r11 byte for byte.

  python -B tools/prepare_beta2_r12.py --plan
  python -B tools/prepare_beta2_r12.py
  python -B tools/prepare_beta2_r12_area_x2.py --verify <zip>     # Phase 6B entry point
"""

import argparse
import json
import subprocess
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER
from prepare_beta2_r6 import CONTENT, RELEASE, RUNTIME, Projection, project_combined_renderer, write_archive
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, load, verify_dll_contract
from prepare_beta2_r11 import STEAM, SPLASH, VERSION, VARIANT, archive_path, receipt_path, replace_pin
from project_patch_icons import GUI

PARENT_REVISION, REVISION, STARTUP = 'r11', 'r12', 'splash'
WORK = ROOT / 'build/beta2-r12'
RENDERER = WORK / 'renderer-ninja/InfinityEngine-Enhancer.dll'
SPLASH_SOURCE = RELEASE / 'release-inputs/startup/beta.2-r12/BG2HD-Splash.exe'
SPLASH_SHA = '1A602A3E6260CF439D42704CE264FB35E3766C3735298ECA0CEF2E1AA56BF2E7'
OLD_SPLASH_SHA = '0794CA92D5E8B90833FD5639DF0D4E9B8DDA18F4A7ECC4D49057EC1C40CA6F38'
OPTIMIZATION = 'bg2hd/manifests/optimization-release.json'
LOADER_LOG = 'InfinityLoader-startup.log'


def project_splash(projection, build):
    data = SPLASH_SOURCE.read_bytes()
    require(sha_bytes(data) == SPLASH_SHA, 'Frozen r12 splash differs')
    require(b'B\0G\0'b'2\0H\0D\0-\0S\0p\0l\0a\0s\0h\0.\0e\0x\0e\0' in data, 'Splash lacks its VERSIONINFO')
    require(b'ResumeThread' not in data and b'UpdateProcThreadAttribute' not in data and
            b'SHGetPropertyStoreForWindow' not in data, 'Splash still imports a Defender-flagged API')
    runtime = projection.runtime
    old = runtime['startup_splash']['launcher']
    require(old['sha256'].upper() == OLD_SPLASH_SHA, 'Unexpected r11 splash contract')
    text = replace_pin(json.dumps(runtime), OLD_SPLASH_SHA, SPLASH_SHA, 2)
    runtime = json.loads(text)
    runtime['startup_splash']['launcher']['bytes'] = len(data)
    runtime['startup_splash']['loader_log'] = LOADER_LOG
    projection.runtime = runtime
    projection.metadata[SPLASH] = data
    steam = (RELEASE / STEAM).read_bytes()
    require(b'$splash.loader_log' in steam and b'startup_banner' in steam, 'Packaged Steam script lacks r12 log mode')
    projection.metadata[STEAM] = steam
    total = len(data) + runtime['startup_splash']['image']['bytes']
    build['installed_payload']['startup_splash_bytes'] = total
    optimization = json.loads(projection.read(OPTIMIZATION))
    if 'startup_splash_bytes' in optimization.get('installed', {}):
        optimization['installed']['startup_splash_bytes'] = total
        projection.metadata[OPTIMIZATION] = json_bytes(optimization)
    build['startup_launch'] = 'splash-shim (r12 hardened BG2HD-Splash.exe, loader-owned log)'


def projection(parent, parent_digest):
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant']) ==
            (VERSION, PARENT_REVISION, VARIANT) and build['startup_launch'].startswith('splash'),
            'Invalid r11 x2 splash parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata = {}
    contract = verify_dll_contract(RENDERER, WATER_REGISTRY)
    renderer = RENDERER.read_bytes()
    for marker in (b'Native creature occlusion SDF active', b'EnableCreatureSpriteInterpolation',
                   b'BG2HD splash launcher detected; banner, console and watcher left to it'):
        require(marker in renderer, f'The r12 renderer lacks {marker!r}')
    project_combined_renderer(parent, build, metadata, RENDERER, water_contract=contract)
    project = Projection(parent, metadata)
    project_splash(project, build)
    project.finish(build)
    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (
        header + f'\n\n## {VERSION} {REVISION} (animations de décor {VARIANT}, {STARTUP})\n\n'
        '- Lanceur splash durci contre la détection Defender (Trojan:Win32/Bearfoos.B!ml) : informations de version, '
        'manifeste, plus de processus suspendu ni de sorties redirigées.\n'
        '- Journal du loader écrit par InfinityLoader (InfinityLoader-startup.log) ; icônes du jeu posées par la DLL.\n\n'
        + history.lstrip('\n')).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (
        f'BG2 HD Visual Project {VERSION} {REVISION} - {VARIANT} area animations variant, {STARTUP}\n'
        'BETA LOCALE. Steam lifecycle pending.\n').encode('ascii')
    metadata[BUILD] = json_bytes(build)
    expected = {name: digest for name, digest in project.original.items() if name not in project.removed}
    expected.update({name: digest for name, (_, digest) in project.files.items()})
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    runtime = json.loads(metadata[RUNTIME])
    shipped = {row['destination']: row['sha256'].upper() for row in json.loads(metadata[CONTENT])['entries']}
    for target in runtime['renderer']['startup_loading']['refresh_components']:
        for dest, digest in target['files'].items():
            require(dest not in shipped or digest.upper() == shipped[dest], f'Stale upgrade pin: {dest}')
    require(INSTALLER not in metadata or metadata[INSTALLER] == parent.read(INSTALLER), 'Installer script changed')
    require(GUI not in metadata, 'The r11 GUI must be transferred unchanged')
    print(f'{len(metadata)} rewritten members, {len(project.files)} projected files, '
          f'{len(project.removed)} removed, {len(expected) + 1} final members', flush=True)
    return build, expected, metadata, project.files


def parent_inputs():
    receipt = load(receipt_path(PARENT_REVISION, STARTUP))
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    return receipt, source


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        build, expected, _, _ = projection(parent, receipt['archive']['sha256'])
        require(output.read(GUI) == parent.read(GUI), 'GUI differs from r11')
        require(checksums(output) == expected, 'Inventory or checksums differ from the r11 projection')
        require(json.loads(output.read(BUILD)) == build, 'Build manifest differs')
        require(set(output.namelist()) == set(expected) | {CHECKS}, 'Member inventory differs')
    print('BETA2_R12_AREA_X2_SPLASH=PASSED', flush=True)


def package(plan_only):
    receipt, source = parent_inputs()
    output, record_path = archive_path(REVISION, STARTUP), receipt_path(REVISION, STARTUP)
    partial, sidecar = output.with_suffix('.partial.zip'), output.with_suffix('.zip.sha256')
    parent_digest = receipt['archive']['sha256']
    if not plan_only:
        require(not any(p.exists() for p in (output, partial, sidecar, record_path)),
                'An r12 artifact already exists; preserve it and check its status')
        require(sha(source) == parent_digest, 'Parent r11 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, files = projection(parent, parent_digest)
        if plan_only:
            return
        write_archive(parent, partial, expected, metadata, files)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, area_animation_variant=VARIANT, startup=STARTUP,
                  builder='tools/prepare_beta2_r12.py',
                  parent=dict(revision=PARENT_REVISION, sha256=parent_digest), parent_archive_sha256=parent_digest,
                  renderer_sha256=build['renderer_dll_sha256'], installer_gui=build['visual_installer'],
                  startup_launcher=dict(path=SPLASH, sha256=SPLASH_SHA, source=SPLASH_SOURCE.relative_to(ROOT).as_posix()),
                  fix='splash hardened against Defender Bearfoos.B!ml; loader-owned startup log; '
                      'reporter launched without CREATE_SUSPENDED',
                  qualification=dict(packaged_payload='Phase6B, checked against retained r11 splash parent',
                                     packaged_steam_lifecycle='pending', public_distribution='blocked',
                                     ingame_pending='4 creature 30 fps lots; r12 splash with a loaded game'))
    record['archive'] = dict(path=output.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected) + 1, content_entries=build['content_entries'])
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as stream:
        stream.write(f'{digest}  {output.name}\n')
    with record_path.open('xb') as stream:
        stream.write(json_bytes(record))
    print(f'{output.name}: {digest} ({output.stat().st_size} bytes)', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--verify', type=__import__('pathlib').Path)
    mode.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        package(args.plan)


if __name__ == '__main__':
    main()
