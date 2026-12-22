"""Prepare the validated BG2 HD 60/30 renderer and character-creation UI over r15."""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, DLL, MOD, ROOT, RELEASE, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import CONTENT, RUNTIME, pin, project_combined_renderer, write_archive
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, load, verify_dll_contract
from prepare_beta2_r11 import VERSION, VARIANT, archive_path, receipt_path
from project_ui_chargen_buttons import CANDIDATE as UI_CANDIDATE, project as project_chargen_ui
from project_map_script_reinstall import CANDIDATE as MAP_REINSTALL_CANDIDATE, project as project_map_reinstall

PARENT, REVISION, STARTUP = 'r15', 'r16', 'splash'
SOURCE_COMMIT = '7f5620d1475d6141895d8d13d2c86f8e9b1cb68e'
RENDERER = RELEASE / 'release-inputs/renderer/beta.2-r16-60fps/InfinityEngine-Enhancer.dll'
RENDERER_SHA = 'CF386A231D4EEA236B087CE28EB72B9C646C1BA94060397F67E9BC9F6B38A00D'
PARENT_RENDERER_SHA = '7E712F2B54BE259A86F6EF5EC28EC4E75C404A964EAD5BAC66811DC3C40E4A0F'
HELPER = ROOT / 'engine/InfinityLoader/patches/BG2HD_TooltipHover_Patch.lua'
GUARD_SOURCE = ROOT / 'engine/InfinityLoader/patches/BG2HD_Renderer60fps.lua'
HELPER_MEMBER = 'bg2hd/renderer/EEex_scripts/BG2HD_TooltipHover_Patch.lua'
HELPER_SHA = '4ED0D2A2B68AD98528580292B413C791AFD563914AD24CCBBCE268B1C916CF3F'
GUARD = 'bg2hd/renderer/override/M_IEEE.lua'
INSTALLER = 'bg2hd/tools/bg2hd-renderer.ps1'
BUNDLE, OPTIMIZATION = MOD + 'renderer-bundle.json', MOD + 'optimization-release.json'
RECONCILIATION = MOD + 'release-reconciliation.json'
WATER_SHADER_SOURCE = ROOT / 'pipeline/water/requests/ilmater-water-compatibility-20261222-v1'
WATER_SHADER_PAIR = {
    'fpSEAM.glsl': 'F7D8CF213D51150DB9133CC811B2B746399333EB200974F5B03C39560659854F',
    'fpTone.glsl': '648099ED88C7189B3D1A61BAA65EE85FA1B4B295EBC4C199914036ED6BFE116D',
}
CANDIDATE = RELEASE / 'manifests/beta.2-r16-projection-candidate-v4.json'


def lf(path):
    return path.read_bytes().replace(b'\r\n', b'\n')


def parent_inputs():
    receipt = load(receipt_path(PARENT, STARTUP))
    parent = ROOT / receipt['archive']['path']
    require(parent.stat().st_size == receipt['archive']['bytes'], 'Parent ZIP size differs')
    return receipt, parent


def projection(parent, parent_digest):
    renderer = pin(RENDERER, RENDERER_SHA)
    build = json.loads(parent.read(BUILD))
    require((build['version'], build['revision'], build['area_animation_variant'],
             build['renderer_dll_sha256']) == (VERSION, PARENT, VARIANT, PARENT_RENDERER_SHA)
            and build['startup_launch'].startswith('splash'), 'Invalid r15 x2 parent')
    require(all(marker in renderer.read_bytes() for marker in (
        b'EEex precise frame wait installed', b'Creature pose prefetch: camera neighborhood',
        b'V21 area map rectangle replayed after custom video')), 'Validated renderer markers missing')
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata = {}
    project_combined_renderer(parent, build, metadata, renderer,
                              water_contract=verify_dll_contract(renderer, WATER_REGISTRY))

    guard, helper, installer = lf(GUARD_SOURCE), lf(HELPER), lf(RELEASE / INSTALLER)
    require(sha_bytes(helper) == HELPER_SHA, 'Tooltip helper differs from Steam QA')
    require(b'_set(60, true, true)' in guard and b'_set(30, true, true)' in guard,
            'Fixed 60/30 live options missing')
    require(b'0B5C59D89F9F06910C717F61C5687DB4E41F24790535121F389F55CCAA82DDFE' in installer,
            'Generated EEex patch pin missing')
    metadata.update({GUARD: guard, HELPER_MEMBER: helper, INSTALLER: installer})
    bundle = json.loads(metadata[BUNDLE])
    guard_row, = [row for row in bundle['files'] if row['path'] == 'override/M_IEEE.lua']
    require(sha_bytes(parent.read(GUARD)) == guard_row['sha256'], 'Parent guard pin differs')
    guard_row.update(bytes=len(guard), sha256=sha_bytes(guard))
    bundle['files'].append(dict(path='EEex_scripts/BG2HD_TooltipHover_Patch.lua',
                                bytes=len(helper), sha256=HELPER_SHA))
    bundle['validation_required'].append('60 FPS/30 Hz and EEex tooltip patch installation, migration and restoration')
    # Retain exact bytes of the PC-pro-approved compatibility shaders. Do not normalize GLSL.
    for name, digest in WATER_SHADER_PAIR.items():
        path = f'override/{name}'
        member = f'bg2hd/renderer/{path}'
        row, = [item for item in bundle['files'] if item['path'] == path]
        require(sha_bytes(parent.read(member)) == row['sha256'], f'Parent shader pin differs: {name}')
        data = pin(WATER_SHADER_SOURCE / name, digest).read_bytes()
        metadata[member] = data
        row.update(bytes=len(data), sha256=digest)
    bundle['validation_required'].append('Packaged PC-pro-approved water shader pair, Steam installation lifecycle pending')
    metadata[BUNDLE] = json_bytes(bundle)
    total = sum(row['bytes'] for row in bundle['files'])
    optimization = json.loads(metadata[OPTIMIZATION])
    optimization['installed']['renderer_manifest_bytes'] = total
    metadata[OPTIMIZATION] = json_bytes(optimization)
    build['installed_payload']['renderer_manifest_bytes'] = total

    runtime = json.loads(metadata[RUNTIME])
    contracts = runtime['renderer']
    contracts['active_development_install'].update(sha256=RENDERER_SHA, bytes=renderer.stat().st_size,
        qa_evidence='engine/InfinityEngine-Enhancer/source-patchee/docs/validation/eeex-60fps-beta.md')
    contracts['creature_sprite_runtime']['interpolation'] = 'QPC-synchronized 30 Hz poses and positions at 60 FPS; visible camera-neighborhood/equipment metadata prefetch'
    contracts['frame_pacing'] = dict(render_fps=60, simulation_hz=30, eeex_version='1.2.0',
        renderer_sha256=RENDERER_SHA, timer='high-resolution waitable timer, EEex deadlines retained',
        profile_policy='live options only', tooltip_helper_sha256=HELPER_SHA,
        tooltip_stock_sha256='8E4D9506DDB1AE2EBE16E34BA07D89BA9E4671FCF6C0CF1946A7849A160FF002',
        tooltip_installed_sha256='0B5C59D89F9F06910C717F61C5687DB4E41F24790535121F389F55CCAA82DDFE',
        map_disk_cache=False, qa='Steam dev accepted 2026-12-22')
    compatibility = dict(
        shaders={f'override/{name}': digest for name, digest in WATER_SHADER_PAIR.items()},
        source=WATER_SHADER_SOURCE.relative_to(ROOT).as_posix(),
        qa='PC pro r16: AR0703, three other water maps and AR0900; user selected compatibility shaders 2026-12-22',
        enable_water_effect=True, enable_water_overlay_route2=True, water_overlay_strength=1.0)
    water = contracts['map_water_runtime']
    water['shader_compatibility'] = compatibility
    reconciliation = json.loads(metadata[RECONCILIATION])
    reconciliation['water']['shader_compatibility'] = compatibility
    metadata[RECONCILIATION] = json_bytes(reconciliation)
    water['evidence'].update(bytes=len(metadata[RECONCILIATION]), sha256=sha_bytes(metadata[RECONCILIATION]))
    metadata[RUNTIME] = json_bytes(runtime)
    projectile_member = MOD + 'projectile-motion-release-candidate.json'
    projectile = json.loads(parent.read(projectile_member))
    projectile['render_cadence']['beta2_r16'] = dict(target_fps=60, simulation_hz=30,
        guard_sha256=sha_bytes(guard), renderer_sha256=RENDERER_SHA)
    metadata[projectile_member] = json_bytes(projectile)

    header, history = parent.read('CHANGELOG.md').decode('utf-8-sig').split('\n', 1)
    metadata['CHANGELOG.md'] = (header + f'\n\n## {VERSION} {REVISION} (animations de décor {VARIANT}, {STARTUP})\n\n'
        '- Rendu à 60 FPS, simulation à 30 Hz et régulation haute résolution.\n'
        '- Déplacements, poses et équipements de créatures synchronisés ; préchargement proche de la caméra.\n'
        '- Infobulles corrigées et atlas d’interface préparés dès le démarrage.\n'
        '- Interface : 89 images de boutons et contrôles de création du personnage en SeedVR2 7B ×4.\n'
        '- Réinstallation des scripts des cartes AR2100, AR1504, AR1512 et AR3021 corrigée.\n'
        '- Shaders de l’eau compatibles PC pro : correction des flashs noirs, effet et Route 2 conservés.\n'
        '- Aucun cache de cartes supplémentaire sur disque.\n\n' + history.lstrip('\n')).encode('utf-8')
    metadata['BUILD-STATUS.txt'] = (f'BG2 HD Visual Project {VERSION} {REVISION} - x2 area animations, splash\n'
                                    'BETA LOCALE. Steam lifecycle pending.\n').encode('ascii')
    metadata[BUILD] = json_bytes(build)
    previous = checksums(parent)
    expected = dict(previous)
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    require(set(expected) - set(previous) == {HELPER_MEMBER}, 'Unexpected new package members')
    require(CONTENT not in metadata and sha_bytes(parent.read(CONTENT)) == build['content_manifest_sha256'],
            'Content manifest unexpectedly changed')
    require(expected[DLL] == RENDERER_SHA and expected[HELPER_MEMBER] == HELPER_SHA, 'Runtime pins differ')
    original_entries = build['content_entries']
    ui = project_chargen_ui(parent, build, metadata)
    require(build['content_entries'] == original_entries + ui['incremental']['new_files'],
            'Unexpected number of character-creation UI entries')
    project_map_reinstall(parent, metadata)
    metadata[BUILD] = json_bytes(build)
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    require(len(set(expected) - set(previous)) == 1 + ui['incremental']['new_files'],
            'Unexpected number of new UI package members')
    return build, expected, metadata


def plan(receipt, parent, build, expected, metadata):
    previous = checksums(parent)
    changed = {name: dict(bytes=len(data), sha256=expected[name]) for name, data in sorted(metadata.items())
               if previous.get(name) != expected[name]}
    return dict(schema='beta.2-r16-projection-candidate-v4', status='prepared-steam-dev-and-pc-pro-water-accepted-package-pending',
                revision=REVISION, parent=dict(revision=PARENT, sha256=receipt['archive']['sha256']),
                source_commit=SOURCE_COMMIT, renderer_source=RENDERER.relative_to(ROOT).as_posix(),
                renderer_sha256=RENDERER_SHA, changed_members=changed, content_unchanged=False,
                ui_candidate=UI_CANDIDATE.relative_to(ROOT).as_posix(),
                ui_candidate_sha256=sha_bytes(UI_CANDIDATE.read_bytes()),
                map_reinstall_candidate=MAP_REINSTALL_CANDIDATE.relative_to(ROOT).as_posix(),
                map_reinstall_candidate_sha256=sha_bytes(lf(MAP_REINSTALL_CANDIDATE)),
                water_shader_source=WATER_SHADER_SOURCE.relative_to(ROOT).as_posix(),
                water_shaders_sha256=WATER_SHADER_PAIR,
                final_members=len(expected)+1, content_entries=build['content_entries'],
                renderer_manifest_bytes=build['installed_payload']['renderer_manifest_bytes'],
                qa='60/30 renderer and character-creation UI Steam dev; compatibility water shaders PC pro selected 2026-12-22; package lifecycle pending')


def main(args):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent:
        build, expected, metadata = projection(parent, receipt['archive']['sha256'])
        candidate = plan(receipt, parent, build, expected, metadata)
        if args.record_plan:
            with CANDIDATE.open('xb') as stream:
                stream.write(json_bytes(candidate))
        elif CANDIDATE.is_file():
            require(load(CANDIDATE) == candidate, 'Prepared projection differs from pinned plan')
        if args.stage:
            # Renderer fixtures and UI delta only. No full payload or ZIP reconstruction.
            for name in set(metadata) | {f'bg2hd/renderer/{row["path"]}' for row in json.loads(metadata[BUNDLE])['files']}:
                target = args.stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(metadata[name] if name in metadata else parent.read(name))
            parent_rows = json.loads(parent.read(BUNDLE))['files']
            for name in {BUNDLE, INSTALLER} | {f'bg2hd/renderer/{row["path"]}' for row in parent_rows}:
                target = args.stage / 'parent-r15' / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(parent.read(name))
        if args.build:
            require(CANDIDATE.is_file(), 'Record and review the plan first')
            output = archive_path(REVISION, STARTUP)
            partial = output.with_suffix('.partial.zip')
            require(not output.exists() and not partial.exists(), 'Preserve existing r16 artifact')
            require(sha(source) == receipt['archive']['sha256'], 'Parent archive hash differs')
            write_archive(parent, partial, expected, metadata, {})
            subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE / 'tools/Test-BG2HD-Phase6BPackage.ps1'),
                            '-ArchivePath', str(partial)], check=True)
            with ZipFile(partial) as result:
                require(checksums(result) == expected and set(result.namelist()) == set(expected) | {CHECKS},
                        'Archive differs from prepared projection')
            partial.rename(output)
            digest = sha(output)
            with output.with_suffix('.zip.sha256').open('x', encoding='ascii') as stream:
                stream.write(f'{digest}  {output.name}\n')
            record = dict(receipt, revision=REVISION, parent=candidate['parent'],
                          parent_archive_sha256=receipt['archive']['sha256'], renderer_sha256=RENDERER_SHA,
                          renderer_dll_sha256=RENDERER_SHA, builder='tools/prepare_beta2_r16_area_x2.py',
                          candidate=CANDIDATE.relative_to(RELEASE).as_posix(), beta_final_local=False,
                          fix='Validated 60 FPS/30 Hz renderer, tooltip fix, sprite/UI prefetch, character-creation UI, map script reinstall and PC-pro water compatibility',
                          qualification=dict(packaged_payload='Phase 6B verified', packaged_steam_lifecycle='pending',
                                             public_distribution='blocked'),
                          archive=dict(path=output.relative_to(ROOT).as_posix(), bytes=output.stat().st_size,
                                       sha256=digest, members=len(expected)+1, content_entries=build['content_entries']))
            with receipt_path(REVISION, STARTUP).open('xb') as stream:
                stream.write(json_bytes(record))
        print(f'{len(candidate["changed_members"])} changes; {candidate["final_members"]} members; '
              f'{candidate["content_entries"]} content entries', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', action='store_true', help='verify the prepared plan (default)')
    parser.add_argument('--record-plan', action='store_true')
    parser.add_argument('--stage', type=Path, help='write renderer test fixture and UI delta only')
    parser.add_argument('--build', action='store_true', help='explicitly build the local archive later')
    main(parser.parse_args())
