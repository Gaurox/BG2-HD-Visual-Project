"""Repackage a verified local candidate with Phase 6B build metadata and ZIP timestamps."""

import argparse
import json
from pathlib import Path
import struct
import sys
import zipfile

from build_volume_candidate import (BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, ZIP_EPOCH,
                                    checksums, json_bytes, require, sha, sha_bytes, transfer_entry)
from project_ar0516_sphinct import project_ar0516_sphinct
from project_ar1600_water import project_ar1600_water, verify_ar1600_archive
from project_ar1300_bridge import project_ar1300_bridge, verify_ar1300_archive
from project_ar0204_bridge import project_ar0204_bridge, verify_ar0204_archive
from project_ar1504_trap import project_ar1504_trap, verify_ar1504_archive
from project_ar2806_vine import project_ar2806_vine, verify_ar2806_archive
from project_ar3017_glass import project_ar3017_glass, verify_ar3017_archive
from project_ar2800_gate02 import project_ar2800_gate02, verify_ar2800_archive
from project_ar2804_waterfall import project_ar2804_waterfall, verify_ar2804_waterfall_archive
from project_ar2100_shaft import project_ar2100_shaft, verify_ar2100_archive
from project_ar1512_trap import (
    project_ar1512_trap, project_ar1514_trap, project_ar3021_eggs, project_ar2900_eyes,
    verify_ar1512_archive, verify_ar1514_archive, verify_ar3021_archive, verify_ar2900_archive,
)
from project_patch_icons import project_patch_icons

sys.path.insert(0, str(ROOT / 'engine/InfinityEngine-Enhancer/source-patchee/tools'))
from generate_water_route2_registry import default_input, verify_content_pages


FIXED_TIMESTAMP = '1980-01-01T00:00:00Z'
LAUNCHERS = {'bootstrap_launcher_sha256': 'Install-BG2HD.exe',
             'uninstall_launcher_sha256': 'Uninstall-BG2HD.exe'}
GUARD = 'bg2hd/renderer/override/M_IEEE.lua'


def fps_default_update(base, build):
    bundle_member = f'{MOD}renderer-bundle.json'
    optimization_member = f'{MOD}optimization-release.json'
    bundle = json.loads(base.read(bundle_member))
    guard, = [file for file in bundle['files'] if file['path'] == 'override/M_IEEE.lua']
    source = (RELEASE / GUARD).read_bytes()
    require(len(base.read(GUARD)) == guard['bytes']
            and sha_bytes(base.read(GUARD)) == guard['sha256'], 'Parent renderer guard differs')
    delta = len(source) - guard['bytes']
    guard.update(bytes=len(source), sha256=sha_bytes(source))
    optimization = json.loads(base.read(optimization_member))
    optimization['installed']['renderer_manifest_bytes'] += delta
    build['installed_payload']['renderer_manifest_bytes'] += delta
    return {GUARD: source, bundle_member: json_bytes(bundle),
            optimization_member: json_bytes(optimization)}


def verify_headers(archive, expected):
    require(checksums(archive) == expected, 'Unexpected checksum changes')
    names = archive.namelist()
    require(names == sorted(names), 'ZIP entries are out of order')
    for member in archive.infolist():
        archive.fp.seek(member.header_offset + 10)
        time, date = struct.unpack('<HH', archive.fp.read(4))
        require(member.date_time == ZIP_EPOCH and (time, date) == (0, 33),
                f'ZIP timestamp differs: {member.filename}')


def verify_water_projection(base, metadata, checksums):
    content_member = f'{MOD}content.json'
    content = metadata[content_member] if content_member in metadata else base.read(content_member)
    pages = verify_content_pages(json.loads(content)['entries'], default_input())
    tp2 = metadata[TP2] if TP2 in metadata else base.read(TP2)
    tp2 = tp2.decode('utf-8-sig').replace('\r\n', '\n')
    verified = set()
    for member, dest in COPY.findall(tp2):
        destination = dest.replace('\\', '/').lower()
        if destination not in pages:
            continue
        size, digest = pages[destination]
        require(checksums.get(member) == digest, f'TP2 Route 2 source differs: {dest}')
        actual_size = len(metadata[member]) if member in metadata else base.getinfo(member).file_size
        require(actual_size == size, f'TP2 Route 2 source size differs: {dest}')
        verified.add(destination)
    require(pages.keys() == verified, 'TP2 misses required Route 2 pages')


def carry_water_renderer(base, build, metadata):
    def manifest(name):
        member = f'{MOD}{name}.json'
        return json.loads(metadata[member] if member in metadata else base.read(member))

    bundle = manifest('renderer-bundle')
    runtime = manifest('runtime-compatibility')
    optimization = manifest('optimization-release')
    reconciliation = manifest('release-reconciliation')
    working = json.loads((RELEASE / 'manifests/renderer-bundle.json').read_bytes())
    compatibility = json.loads((RELEASE / 'manifests/runtime-compatibility.json').read_bytes())
    water = runtime['renderer']['map_water_runtime']
    working_water = compatibility['renderer']['map_water_runtime']
    require(water['build_contract'] == working_water['build_contract'],
            'The parent and working renderer use different Route 2 registries')

    paths = ('InfinityEngine-Enhancer.dll', 'override/fpSEAM.glsl', 'override/fpTone.glsl')
    for path in paths:
        row, = [file for file in bundle['files'] if file['path'] == path]
        approved, = [file for file in working['files'] if file['path'] == path]
        member = f'bg2hd/renderer/{path}'
        data = (RELEASE / member).read_bytes()
        require((len(data), sha_bytes(data)) == (approved['bytes'], approved['sha256']),
                f'Working renderer differs from its manifest: {path}')
        metadata[member] = data
        row.update(approved)

    bundle['build_environment'] = working['build_environment']
    dll_sha = working_water['dll_sha256']
    water['dll_sha256'] = dll_sha
    for key in ('active_development_install', 'reproducible_source_build'):
        runtime['renderer'][key] = compatibility['renderer'][key]
    reconciliation['renderer'].update(
        sha256=dll_sha, source='releases/BG2-HD-Upscale/bg2hd/renderer/InfinityEngine-Enhancer.dll')
    evidence = json_bytes(reconciliation)
    water['evidence'].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    optimization['renderer_sha256'] = dll_sha
    size = sum(row['bytes'] for row in bundle['files'])
    optimization['installed']['renderer_manifest_bytes'] = size
    build['installed_payload']['renderer_manifest_bytes'] = size
    build['renderer_dll_sha256'] = dll_sha
    metadata.update({f'{MOD}renderer-bundle.json': json_bytes(bundle),
                     f'{MOD}runtime-compatibility.json': json_bytes(runtime),
                     f'{MOD}optimization-release.json': json_bytes(optimization),
                     f'{MOD}release-reconciliation.json': evidence})


def repack(source, output, *, eeex_fps_default=False, project=None,
           renderer_update=carry_water_renderer, ar1504_gui=None, ar2806_gui=None,
           ar2806_parasites=False, ar3017_gui=None, ar2800_gui=None, ar2100_gui=None,
           ar1512_gui=None, ar1514_gui=None, ar3021_gui=None, ar2900_gui=None, ar0204_gui=None,
           patch_icons=None, next_revision=None, plan=False):
    require(sum(value is not None for value in
                (ar1504_gui, ar2806_gui, ar3017_gui, ar2800_gui, ar2100_gui,
                 ar1512_gui, ar1514_gui, ar3021_gui, ar2900_gui, ar0204_gui)) <= 1,
            'Project one map event at a time')
    require(not ar2806_parasites or ar2806_gui, 'AR2806 parasites require the Tree of Life GUI projection')
    parent_sha = source.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()
    if not plan:
        require(sha(source) == parent_sha, 'Parent ZIP SHA-256 differs')
    partial = output.with_suffix('.partial.zip')
    sidecar = output.with_suffix('.zip.sha256')
    if not plan:
        require(not any(path.exists() for path in (output, partial, sidecar)), 'Choose a new output path')

    with zipfile.ZipFile(source) as base:
        expected = checksums(base)
        build = json.loads(base.read(BUILD))
        beta = build['package_kind'] == 'local-open-beta'
        if beta:
            require(build['version'] == '0.1.0-beta.2' and next_revision is not None,
                    'Expected a beta.2 successor with --next-revision')
            old_revision, new_revision = build['revision'], next_revision
            require(all(revision.startswith('r') and revision[1:].isdigit()
                        for revision in (old_revision, new_revision))
                    and int(new_revision[1:]) > int(old_revision[1:]) >= 5,
                    'Choose a new revision after beta.2 r5')
            require(not any((eeex_fps_default, ar1504_gui, ar2806_gui, ar3017_gui, ar2800_gui, ar2100_gui,
                             ar1512_gui, ar1514_gui, ar3021_gui, ar2900_gui, ar0204_gui, patch_icons)),
                    'Alpha-specific options cannot be used for a beta.2 successor')
            build.update(revision=new_revision, validated_in_game=False)
        else:
            require(build['package_kind'] == 'local-alpha-not-public' and next_revision is None,
                    'Expected a local candidate')
        has_ar1504 = has_ar2800 = has_ar1512 = False
        if not beta:
            has_ar1504 = verify_ar1504_archive(base)
            verify_ar2806_archive(base)
            verify_ar3017_archive(base)
            has_ar2800 = verify_ar2800_archive(base)
            verify_ar2100_archive(base)
            has_ar1512 = verify_ar1512_archive(base)
            verify_ar1514_archive(base)
            verify_ar3021_archive(base)
            verify_ar2900_archive(base)
            verify_ar0204_archive(base)
        for key, name in LAUNCHERS.items():
            digest = sha_bytes(base.read(name))
            require(digest == expected[name], f'Parent launcher differs: {name}')
            build[key] = digest
        build['fixed_zip_timestamp_utc'] = FIXED_TIMESTAMP
        metadata = fps_default_update(base, build) if eeex_fps_default else {}
        removed = set()
        if project is not None:
            updates, removed = project(base, build)
            metadata.update(updates)
            for name in removed:
                del expected[name]
        # Keep the validated shared DLL when repacking an already projected package.
        if renderer_update is not None and not (renderer_update is carry_water_renderer and (beta or has_ar1504)):
            renderer_update(base, build, metadata)
        if beta:
            project_ar2804_waterfall(base, build, metadata)
            metadata['BUILD-STATUS.txt'] = (
                f"BG2 HD Visual Project {build['version']} {next_revision}\nBETA LOCALE. Steam lifecycle pending.\n"
            ).encode()
        elif ar1504_gui is not None:
            project_ar1504_trap(base, build, metadata, removed, ar1504_gui)
        elif ar2806_gui is not None:
            project_ar2806_vine(base, build, metadata, removed, ar2806_gui, include_parasites=ar2806_parasites)
        elif ar3017_gui is not None:
            project_ar3017_glass(base, build, metadata, removed, ar3017_gui)
        elif ar2800_gui is not None:
            project_ar2800_gate02(base, build, metadata, removed, ar2800_gui)
        elif ar2100_gui is not None:
            if not has_ar2800:
                project_ar2800_gate02(base, build, metadata, removed, ar2100_gui)
            project_ar2100_shaft(base, build, metadata, removed, ar2100_gui)
        elif ar1512_gui is not None:
            project_ar1512_trap(base, build, metadata, removed, ar1512_gui)
        elif ar1514_gui is not None:
            if not has_ar1512:
                project_ar1512_trap(base, build, metadata, removed, ar1514_gui)
            project_ar1514_trap(base, build, metadata, removed, ar1514_gui)
        elif ar3021_gui is not None:
            project_ar3021_eggs(base, build, metadata, removed, ar3021_gui)
        elif ar2900_gui is not None:
            project_ar2900_eyes(base, build, metadata, removed, ar2900_gui)
        elif ar0204_gui is not None:
            project_ar0204_bridge(base, build, metadata, removed, ar0204_gui)
        elif patch_icons is None or project is not None:
            project_ar0516_sphinct(base, build, metadata, removed, expected)
            project_ar1600_water(base, build, metadata, removed, expected)
            if not has_ar1504:
                project_ar1300_bridge(base, build, metadata, removed, expected)
        if patch_icons is not None:
            launcher, gui = patch_icons
            project_patch_icons(base, build, metadata, launcher.read_bytes(), gui.read_bytes())
        build['source_archive_sha256'] = parent_sha
        metadata[BUILD] = json_bytes(build)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        verify_water_projection(base, metadata, expected)
        if plan:
            print(json.dumps(dict(version=build['version'], revision=build.get('revision'), parent_zip_sha256=parent_sha,
                                  renderer_dll_sha256=build['renderer_dll_sha256'],
                                  changed_members=sorted(metadata), zip_members=len(expected)+1), indent=2))
            return
        metadata[CHECKS] = ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())).encode('ascii')

        output.parent.mkdir(parents=True, exist_ok=True)
        entries = sorted((set(base.namelist()) - removed) | metadata.keys())
        with zipfile.ZipFile(partial, 'x') as out:
            for i, name in enumerate(entries, 1):
                if name in metadata:
                    info = zipfile.ZipInfo(name, ZIP_EPOCH)
                    info.external_attr = (base.getinfo(name).external_attr
                                          if name in base.NameToInfo else 0o644 << 16)
                    out.writestr(info, metadata[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
                else:
                    transfer_entry(base, out, base.getinfo(name), fixed_timestamp=True)
                if i % 5000 == 0:
                    print(f'{i}/{len(entries)} entries written', flush=True)

    with zipfile.ZipFile(partial) as archive:
        verify_headers(archive, expected)
        if beta:
            verify_ar2804_waterfall_archive(archive)
        else:
            verify_ar1600_archive(archive)
            verify_ar1300_archive(archive)
            verify_ar1504_archive(archive)
            verify_ar2806_archive(archive)
            verify_ar3017_archive(archive)
            verify_ar2800_archive(archive)
            verify_ar2100_archive(archive)
            verify_ar1512_archive(archive)
            verify_ar1514_archive(archive)
            verify_ar3021_archive(archive)
            verify_ar2900_archive(archive)
            verify_ar0204_archive(archive)
    digest = sha(partial)
    partial.rename(output)
    with sidecar.open('x', encoding='ascii') as file:
        file.write(f'{digest}  {output.name}\n')
    print(json.dumps(dict(zip_sha256=digest, parent_zip_sha256=parent_sha, zip_members=len(entries),
                          zip_bytes=output.stat().st_size), indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--eeex-fps-default', action='store_true',
                        help='Include the renderer startup script that seeds the EEex FPS limit.')
    parser.add_argument('--keep-parent-renderer', action='store_true',
                        help='Keep the parent renderer except for DLLs selected by release candidates.')
    parser.add_argument('--patch-icons', type=Path, nargs=2, metavar=('LAUNCHER', 'GUI'),
                        help='Include the rebuilt HD launcher and installer with the official desktop icon.')
    parser.add_argument('--plan', action='store_true')
    parser.add_argument('--next-revision', help='Build a new beta.2 revision from r5 or later, including AR2804.')
    map_event = parser.add_mutually_exclusive_group()
    map_event.add_argument('--ar1504-gui', type=Path, help='Project the AR1504 trap with this rebuilt GUI.')
    map_event.add_argument('--ar2806-gui', type=Path, help='Project the AR2806 branch with this rebuilt GUI.')
    map_event.add_argument('--ar3017-gui', type=Path, help='Project the AR3017 scene with this rebuilt GUI.')
    map_event.add_argument('--ar2800-gui', type=Path, help='Project the AR2800 gate with this rebuilt GUI.')
    map_event.add_argument('--ar2100-gui', type=Path, help='Project the AR2100 shaft with this rebuilt GUI.')
    map_event.add_argument('--ar1512-gui', type=Path, help='Project the AR1512 trap with this rebuilt GUI.')
    map_event.add_argument('--ar1514-gui', type=Path, help='Project AR1514 and its AR1512 prerequisite with this rebuilt GUI.')
    map_event.add_argument('--ar3021-gui', type=Path, help='Project AR3021 from the AR1514 parent with this rebuilt GUI.')
    map_event.add_argument('--ar2900-gui', type=Path, help='Project the five AR2900 eyes from the AR3021 parent.')
    map_event.add_argument('--ar0204-gui', type=Path, help='Project the AR0204 bridge using the shared parent renderer.')
    parser.add_argument('--ar2806-parasites', action='store_true', help='Include the accepted AR2806 parasites.')
    args = parser.parse_args()
    renderer = None if args.keep_parent_renderer else carry_water_renderer
    repack(args.source, args.output, eeex_fps_default=args.eeex_fps_default,
           renderer_update=renderer, ar1504_gui=args.ar1504_gui, ar2806_gui=args.ar2806_gui,
           ar2806_parasites=args.ar2806_parasites, ar3017_gui=args.ar3017_gui,
           ar2800_gui=args.ar2800_gui, ar2100_gui=args.ar2100_gui, ar1512_gui=args.ar1512_gui,
           ar1514_gui=args.ar1514_gui, ar3021_gui=args.ar3021_gui, ar2900_gui=args.ar2900_gui,
           ar0204_gui=args.ar0204_gui, patch_icons=args.patch_icons, next_revision=args.next_revision, plan=args.plan)


if __name__ == '__main__':
    main()
