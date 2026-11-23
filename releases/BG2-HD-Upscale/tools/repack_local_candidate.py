"""Repackage a verified local candidate with Phase 6B build metadata and ZIP timestamps."""

import argparse
import json
from pathlib import Path
import struct
import zipfile

from build_volume_candidate import (BUILD, CHECKS, MOD, RELEASE, ZIP_EPOCH, checksums, json_bytes,
                                    require, sha, sha_bytes, transfer_entry)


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


def repack(source, output, *, eeex_fps_default=False, project=None):
    parent_sha = source.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()
    require(sha(source) == parent_sha, 'Parent ZIP SHA-256 differs')
    partial = output.with_suffix('.partial.zip')
    sidecar = output.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (output, partial, sidecar)), 'Choose a new output path')

    with zipfile.ZipFile(source) as base:
        expected = checksums(base)
        build = json.loads(base.read(BUILD))
        require(build['package_kind'] == 'local-alpha-not-public', 'Expected a local candidate')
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
        metadata[BUILD] = json_bytes(build)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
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
    args = parser.parse_args()
    repack(args.source, args.output, eeex_fps_default=args.eeex_fps_default)


if __name__ == '__main__':
    main()
