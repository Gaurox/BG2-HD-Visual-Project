"""Build beta.2 r11 x2 from the retained r10 x2 archive, in two startup flavours.

Delta over r10 x2 (decor animations x2):
- renderer rebuilt from current sources (tools/Build-BG2HDBeta2R11Renderer.ps1): WED occlusion smoothing,
  30 fps creature interpolation, startup shell in the DLL;
- installer GUI r11 (repair progress, repair label, log access) and its external locale file;
- ground items: xBR smoothed registry (component 4320);
- creature sprites: 30 fps catalogue A48EECFE (component 4200) + EnableCreatureSpriteInterpolation;
- startup: `splash` keeps the r10 BG2HD-Splash.exe shim byte for byte; `sans-splash` removes it, Baldur.exe stays a
  copy of InfinityLoader.exe and the DLL draws BG2HD-Startup.png (bg2hd-steam.ps1 `startup_banner`).
The UI buttons, water Route 2 and map fixes are inherited from r10.

  python -B tools/prepare_beta2_r11.py --gui                      # compile the r11 GUI once (pinned input)
  python -B tools/prepare_beta2_r11.py --startup splash --plan
  python -B tools/prepare_beta2_r11.py --startup sans-splash
  python -B tools/prepare_beta2_r11_area_x2.py --verify <zip>     # Phase 6B entry point
"""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, ROOT, TP2, checksums, json_bytes, require, sha, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, bind_gui, compile_gui
from prepare_beta2_r6 import (COMPONENTS, CONTENT, DIST, RELEASE, RUNTIME, Projection, pin,
                              project_combined_renderer, write_archive)
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, load, verify_dll_contract
from project_patch_icons import GUI

sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from run_creature_sprite_x2 import read_sealed_catalog_index  # noqa: E402

VERSION = '0.1.0-beta.2'
PARENT_REVISION, REVISION, VARIANT = 'r10', 'r11', 'x2'
STARTUPS = ('splash', 'sans-splash')
WORK = ROOT / 'build/beta2-r11'
RENDERER = WORK / 'renderer-ninja/InfinityEngine-Enhancer.dll'
GUI_PATH = WORK / 'gui/Install-BG2HD-GUI.exe'
LOCALES = 'bg2hd/tools/bg2hd-locales.txt'
STEAM = 'bg2hd/tools/bg2hd-steam.ps1'
SPLASH = 'bg2hd/startup/BG2HD-Splash.exe'
INTERFACE = 'bg2hd/manifests/interface-installation-release-candidate.json'
STARTUP_CANDIDATE = 'bg2hd/manifests/startup-release-candidate.json'
RECONCILIATION = 'bg2hd/manifests/release-reconciliation.json'

GROUND_COMPONENT, GROUND_DEST = 4320, 'iee-assets/icons/GroundItems-X2.registry'
GROUND_SOURCE = ROOT / 'icons/batches/item-ground-xbr-lisse-runtime-20261214-v1/GroundItems-X2.registry'
GROUND_SHA = 'F97DD9E998E032895CEA6CAFA972BB85E5E4021A05B6E3C21661E72B1B8AD08E'

SPRITE_COMPONENT, SPRITE_PREFIX = 4200, 'iee-assets/creature-sprites/'
SPRITES = RELEASE / 'release-inputs/creature-sprites-30fps-20261216-v1'
CATALOG_SHA = 'A48EECFE22FBB358B296293058264867A2D74311C1AB2C5CCD8BF14D9421F204'


def archive_path(revision, startup=None):
    suffix = f'-{startup}' if startup else ''
    return DIST / f'BG2HD-{VERSION}-windows-local-{revision}-area-animations-{VARIANT}{suffix}.zip'


def receipt_path(revision, startup=None):
    suffix = f'-{startup}' if startup else ''
    return RELEASE / f'manifests/local-archive-beta.2-{revision}-area-animations-{VARIANT}{suffix}.json'


def replace_pin(text, old, new, expected):
    require(text.count(old) == expected, f'Unexpected pin count for {old[:16]}: {text.count(old)}')
    return text.replace(old, new)


def project_ground(projection):
    row = projection.row(GROUND_COMPONENT, GROUND_DEST)
    old = row['sha256'].upper()
    require(old.startswith('C417C12F'), f'Unexpected r10 ground registry {old[:16]}')
    projection.project_file(GROUND_COMPONENT, GROUND_DEST, pin(GROUND_SOURCE, GROUND_SHA, row['bytes']), GROUND_SHA)
    row['model'] = 'xBR4X + lissage ReboutCX'
    runtime = json.dumps(projection.runtime)
    projection.runtime = json.loads(replace_pin(runtime, old, GROUND_SHA, 1))
    reconciliation = projection.read(RECONCILIATION).decode('utf-8')
    projection.metadata[RECONCILIATION] = replace_pin(reconciliation, old, GROUND_SHA, 1).encode('utf-8')
    projection.refresh(GROUND_COMPONENT, GROUND_DEST)


def project_sprites(projection, *, source_folder=SPRITES, catalog_sha=CATALOG_SHA):
    catalog = source_folder / 'CreatureSprites-XN.catalog'
    parsed = read_sealed_catalog_index(pin(catalog, catalog_sha), catalog_sha)
    require(len(parsed['animations']) == 331, 'Unexpected 30 fps animation count')
    shards = {item['registry'].lower(): item for item in parsed['shards']}
    catalog_dest = SPRITE_PREFIX + catalog.name
    template = projection.row(SPRITE_COMPONENT, catalog_dest)
    removed = {key[1] for key in projection.rows if key[0] == SPRITE_COMPONENT and key[1].startswith(SPRITE_PREFIX)
               and key[1] not in shards and key[1] != catalog_dest.lower()}
    for dest in removed:
        del projection.rows[SPRITE_COMPONENT, dest]

    def strip_old(block):
        from build_volume_candidate import COPY
        for source, dest in COPY.findall(block):
            if dest.lower() in removed:
                projection.removed.add(source)
        return '\n'.join(line for line in block.split('\n')
                         if not (match := COPY.fullmatch(line)) or match[2].lower() not in removed)

    projection.replace_actions(SPRITE_COMPONENT, strip_old)
    projection.project_file(SPRITE_COMPONENT, catalog_dest, catalog, catalog_sha)
    for shard in shards.values():
        dest, digest = shard['registry'], shard['sha256']
        path = source_folder / Path(dest).name
        require(path.stat().st_size == shard['registry_bytes'], f'Frozen shard size differs: {path.name}')
        projection.project_file(SPRITE_COMPONENT, dest, path, digest, template=template)
    runtime = projection.runtime
    runtime['renderer']['creature_sprite_runtime'].update(
        catalog_sha256=catalog_sha, compact_shards=len(shards), interpolation='RIFE v4.26 recipe G, 30 fps tables')
    runtime['owned_ini_keys']['sprites-approved-creatures-x2']['Shaders']['EnableCreatureSpriteInterpolation'] = 'true'
    for row in projection.rows.values():
        if row['component_id'] == SPRITE_COMPONENT:
            row['model'] = 'xBR x2 with Character Q3M K6, RIFE 30 fps'
    next(row for row in projection.components['components'] if row['id'] == SPRITE_COMPONENT).update(
        name='Creature sprites (xBR x2, Box, 30 fps, 331 animations)')
    projection.refresh(SPRITE_COMPONENT, catalog_dest)
    return len(removed)


def project_startup(projection, build, startup):
    runtime = projection.runtime
    splash = runtime['startup_splash']
    require(splash and splash['launcher']['sha256'].startswith('0794CA92'), 'Unexpected r10 splash contract')
    if startup == 'splash':
        build['startup_launch'] = 'splash-shim (r10 BG2HD-Splash.exe)'
        return
    image = splash['image']
    runtime['startup_splash'] = None
    runtime['startup_banner'] = dict(image=image, drawn_by='InfinityEngine-Enhancer.dll startup shell',
                                     loader_log='InfinityLoader-startup.log')
    projection.metadata[STEAM] = (RELEASE / STEAM).read_bytes()
    require(b'startup_banner' in projection.metadata[STEAM], 'The packaged Steam script lacks the DLL banner mode')
    projection.removed.add(SPLASH)
    interface = projection.read(INTERFACE).decode('utf-8')
    projection.metadata[INTERFACE] = replace_pin(interface, '"startup_splash.image"', '"startup_banner.image"', 1
                                                 ).encode('utf-8')
    candidate = json.loads(projection.read(STARTUP_CANDIDATE))
    candidate['startup_splash']['status'] = 'retired in r11 sans-splash: Defender Trojan:Win32/Bearfoos.B!ml'
    projection.metadata[STARTUP_CANDIDATE] = json_bytes(candidate)
    build['installed_payload']['startup_splash_bytes'] = image['bytes']
    build['startup_launch'] = 'dll-banner (Baldur.exe = InfinityLoader.exe)'


def projection(parent, parent_digest, startup, gui):
    require(startup in STARTUPS, startup)
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant']) ==
            (VERSION, PARENT_REVISION, VARIANT), 'Invalid r10 x2 parent')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata = {}
    contract = verify_dll_contract(RENDERER, WATER_REGISTRY)
    renderer = RENDERER.read_bytes()
    for marker in (b'Native creature occlusion SDF active', b'Ground item occlusion SDF active',
                   b'EnableCreatureSpriteInterpolation', 'BG2HD-Startup.png'.encode('utf-16le'),
                   b'ui-review-atlases.txt'):
        require(marker in renderer, f'The r11 renderer lacks {marker!r}')
    project_combined_renderer(parent, build, metadata, RENDERER, water_contract=contract)
    metadata[LOCALES] = (RELEASE / LOCALES).read_bytes()
    bind_gui(parent, build, metadata, gui)
    project = Projection(parent, metadata)
    project_ground(project)
    stale = project_sprites(project)
    project_startup(project, build, startup)
    project.finish(build)
    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    launch = ('Démarrage : lanceur splash r10 inchangé.' if startup == 'splash' else
              'Démarrage : lanceur splash retiré, bannière affichée par la DLL ; Baldur.exe = InfinityLoader.exe.')
    metadata['CHANGELOG.md'] = (
        header + f'\n\n## {VERSION} {REVISION} (animations de décor {VARIANT}, {startup})\n\n'
        '- Sprites de créatures interpolés à 30 i/s (331 animations).\n'
        '- Objets au sol xBR lissés.\n'
        '- Bords des masques d’occlusion lissés pour les sprites et les objets au sol.\n'
        '- Installateur : progression et libellé de réparation, accès au journal.\n'
        f'- {launch}\n\n' + history.lstrip('\n')).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (
        f'BG2 HD Visual Project {VERSION} {REVISION} - {VARIANT} area animations variant, {startup}\n'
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
    print(f'{startup}: {len(metadata)} rewritten members, {len(project.files)} projected files, '
          f'{len(project.removed)} removed ({stale} stale sprite shards), {len(expected) + 1} final members', flush=True)
    return build, expected, metadata, project.files


def parent_inputs():
    receipt = load(receipt_path(PARENT_REVISION))
    source = ROOT / receipt['archive']['path']
    require(source.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    return receipt, source


def prepare_gui():
    require(not GUI_PATH.exists(), f'{GUI_PATH} exists; keep it pinned')
    _, source = parent_inputs()
    GUI_PATH.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) as parent:
        gui = compile_gui(parent, {INSTALLER: parent.read(INSTALLER)}, GUI_PATH.parent)
    with GUI_PATH.open('xb') as stream:
        stream.write(gui)
    print(f'{GUI_PATH}: {sha_bytes(gui)}')


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(path) as output:
        build_out = json.loads(output.read(BUILD))
        startup = 'splash' if build_out.get('startup_launch', '').startswith('splash') else 'sans-splash'
        gui = output.read(GUI)
    require(sha_bytes(gui) == sha(GUI_PATH), 'The archived GUI is not the pinned r11 GUI')
    with ZipFile(source) as parent, ZipFile(path) as output:
        build, expected, _, _ = projection(parent, receipt['archive']['sha256'], startup, gui)
        require(checksums(output) == expected, 'Inventory or checksums differ from the r10 projection')
        require(json.loads(output.read(BUILD)) == build, 'Build manifest differs')
        require(set(output.namelist()) == set(expected) | {CHECKS}, 'Member inventory differs')
    print(f'BETA2_R11_AREA_X2_{startup.upper().replace("-", "_")}=PASSED', flush=True)


def package(startup, plan_only):
    receipt, source = parent_inputs()
    output, record_path = archive_path(REVISION, startup), receipt_path(REVISION, startup)
    partial, sidecar = output.with_suffix('.partial.zip'), output.with_suffix('.zip.sha256')
    parent_digest = receipt['archive']['sha256']
    gui = GUI_PATH.read_bytes()
    if not plan_only:
        require(not any(p.exists() for p in (output, partial, sidecar, record_path)),
                'An r11 artifact already exists; preserve it and check its status')
        require(sha(source) == parent_digest, 'Parent r10 SHA-256 differs')
    with ZipFile(source) as parent:
        build, expected, metadata, files = projection(parent, parent_digest, startup, gui)
        if plan_only:
            return
        write_archive(parent, partial, expected, metadata, files)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, area_animation_variant=VARIANT, startup=startup,
                  builder=f'tools/prepare_beta2_r11.py --startup {startup}',
                  parent=dict(revision=PARENT_REVISION, sha256=parent_digest), parent_archive_sha256=parent_digest,
                  renderer_sha256=build['renderer_dll_sha256'], installer_gui=build['visual_installer'],
                  fix='30 fps creature sprites, xBR smoothed ground items, WED occlusion smoothing, '
                      'installer repair fixes; startup ' + startup,
                  qualification=dict(packaged_payload='Phase6B, checked against retained r10 parent',
                                     packaged_steam_lifecycle='pending', public_distribution='blocked',
                                     ingame_pending='4 creature 30 fps lots; DLL startup shell'))
    if startup == 'sans-splash':
        record.pop('startup_launcher', None)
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
    parser.add_argument('--startup', choices=STARTUPS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--gui', action='store_true')
    mode.add_argument('--verify', type=Path)
    mode.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.gui:
        prepare_gui()
    elif args.verify:
        verify(args.verify)
    else:
        if not args.startup:
            parser.error('--startup is required')
        package(args.startup, args.plan)


if __name__ == '__main__':
    main()
