"""Build a separate alpha.15 test ZIP with the complete V10 creature catalog."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

from build_v6 import REMAINING_RUN, ROOT, RUN, input_rows
from verify_v6 import stage_catalog
from workspace_paths import get_path

sys.path.insert(0, str(ROOT / 'releases/BG2-HD-Upscale/tools'))
from build_volume_candidate import (BUILD, CHECKS, COPY, MOD, TP2, WORKERS, checksums,
                                    installed_sizes, json_bytes, require, sha, sha_bytes,
                                    transfer_entry, write_changed)


def load_lots():
    replacements = {}
    frames = 0
    for folder in (RUN, REMAINING_RUN):
        lot = [json.loads(line) for line in (folder / 'conversion.jsonl').read_text(encoding='utf-8').splitlines()]
        report = json.loads((folder / 'verification.json').read_bytes())
        require(report['verified_registries'] == len(lot), f'Incomplete native verification: {folder}')
        frames += report['verified_frames']
        replacements.update({row['old_name']: (row, folder / 'registries' / row['new_name']) for row in lot})
    expected = {Path(row['destination']).name: row['sha256'] for row in input_rows((6, 7, 9))}
    require({name: row['old_sha256'] for name, (row, _) in replacements.items()} == expected,
            'Conversion does not cover the alpha.15 legacy catalog')
    return replacements, frames


def project(base, lots, catalog, catalog_hash, base_hash, full_shards, native_frames):
    def manifest(name):
        return json.loads(base.read(f'{MOD}{name}.json'))

    content = manifest('content')
    layout = manifest('payload-layout')
    transport = layout['restoration_lists'].pop('4200')
    transport_rows = {name: (size, digest) for kind, name, size, digest in
                      (line.split() for line in base.read(transport).decode('utf-8-sig').splitlines())
                      if kind == 'S'}
    files = {}
    redirects = {}
    removed = {transport}
    for row in content['entries']:
        name = Path(row['destination']).name
        if row['kind'] != 'sprite' or (name not in lots and name != catalog.name):
            continue
        origin = f'bg2hd/payload/{row["payload_group"]}/{name}'
        if name == catalog.name:
            path, digest = catalog, catalog_hash
        else:
            candidate, path = lots[name]
            digest = candidate['new_sha256']
            require(transport_rows.pop(origin) == (str(row['bytes']), candidate['old_sha256'])
                    and row['sha256'] == candidate['old_sha256'], f'Unexpected transport row: {origin}')
            removed.add(origin + '.compact')
        new_member = f'bg2hd/payload/{row["payload_group"]}/{path.name}'
        new_destination = str(Path(row['destination']).with_name(path.name)).replace('\\', '/')
        files[new_member] = path, digest
        redirects[origin] = new_member, new_destination
        row.update(source=path.relative_to(ROOT).as_posix(), source_run=path.parent.relative_to(ROOT).as_posix(),
                   bytes=path.stat().st_size, sha256=digest, destination=new_destination,
                   model='Q3m-x2-Nearest-CompactV10')
    require(not transport_rows and len(redirects) == len(files) == len(lots) + 1,
            'Duplicated or missing creature payload')
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    pattern = (r'(?m)^  AT_NOW expand_payload_result ~[^\n]* 4200~\n'
               r'^  ACTION_IF expand_payload_result != 0 THEN BEGIN FAIL [^\n]*\n')
    tp2, count = re.subn(pattern, '', tp2)
    require(count == 1, 'Expected one legacy expansion action for 4200')
    remaining = dict(redirects)

    def copy(match):
        target = remaining.pop(match[1], None)
        return f'  COPY_LARGE ~{target[0]}~ ~{target[1]}~' if target else match[0]

    tp2 = COPY.sub(copy, tp2)
    require(not remaining, 'Some converted creature files are not installed by WeiDU')
    runtime = manifest('runtime-compatibility')
    runtime['renderer']['creature_sprite_runtime']['compact_shards'] = full_shards
    release = manifest('release')
    release['content_scope']['sprites'] += f' Candidat local : {full_shards} feuilles V10.'
    optimization = manifest('optimization-release')
    optimization['sprites']['compact_registries'] = full_shards
    optimization['sprites']['storage_verification'] = {'new_registries': len(lots), 'frames': native_frames}
    optimization['qa_scope'] = 'Native byte verification; the extended V10 lot awaits in-game acceptance.'
    optimization['changed_rows']['sprites'] = full_shards + 1
    destinations, by_kind = installed_sizes(content['entries'])
    installed = optimization['installed']
    installed.update(destinations=destinations, content_bytes=sum(by_kind.values()), by_kind=by_kind)
    content['generated_by'] = 'sprite/research/registry-v10/package_all.py'
    blocks = {f'{MOD}{name}.json': json_bytes(data) for name, data in (
        ('content', content), ('runtime-compatibility', runtime), ('payload-layout', layout),
        ('release', release), ('optimization-release', optimization))}
    blocks[TP2] = tp2.encode()
    blocks['BUILD-STATUS.txt'] = b'BG2 HD Visual Project 0.1.0-alpha.15\nLOCAL V10 CANDIDATE. Game lifecycle pending.\n'
    build = json.loads(base.read(BUILD))
    members = (set(base.namelist()) - removed) | files.keys()
    build.update(source_archive_sha256=base_hash, content_manifest_sha256=sha_bytes(blocks[MOD+'content.json']),
                 archive_payload_files=sum(name.startswith('bg2hd/payload/') for name in members),
                 installed_payload=installed, validated_in_game=False)
    blocks[BUILD] = json_bytes(build)
    return blocks, files, removed, installed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--catalog-dir', type=Path, default=REMAINING_RUN / 'full-catalog')
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--plan', action='store_true')
    args = cli.parse_args()
    lots, frames = load_lots()
    directory = args.catalog_dir
    catalog = directory / 'CreatureSprites-XN.catalog'
    report_file = directory / 'catalog.json'
    if not directory.exists():
        directory.mkdir()
        report_file.write_bytes(json_bytes(stage_catalog([row for row, _ in lots.values()], directory)))
    report = json.loads(report_file.read_bytes())
    require(sha(catalog) == report['catalog_sha256'], 'Combined catalog integrity mismatch')
    backup = get_path('installer_backup_root', required=True) / 'installateur/0.1.0-alpha.15'
    base_path = backup / 'volume-ui-deflate-test-20261122-v1/BG2HD-0.1.0-alpha.15-windows-local-ui-deflate-test.zip'
    base_hash = base_path.with_suffix('.zip.sha256').read_text(encoding='utf-8-sig').split()[0].upper()
    with zipfile.ZipFile(base_path) as base:
        full_shards = len(lots) + sum('/CreatureSprites-XN-' in name and name.endswith('.registry')
                                      for name in base.namelist())
        blocks, files, removed, installed = project(base, lots, catalog, report['catalog_sha256'], base_hash,
                                                     full_shards, frames)
        expected = checksums(base)
        require(removed <= expected.keys(), 'Removed members are absent from the source ZIP')
        destinations = {row['destination'].casefold()
                        for row in json.loads(blocks[MOD+'content.json'])['entries']}
        renderer = json.loads(base.read(MOD+'renderer-bundle.json'))['files']
        installed_bytes = installed['content_bytes'] + sum(
            row['bytes'] for row in renderer if row['path'].casefold() not in destinations
            and row['path'] != 'InfinityEngine-Enhancer.sample.ini')
    print(json.dumps({'v10_registries': full_shards, 'newly_verified_frames': frames, 'installed': installed}, indent=2),
          flush=True)
    if args.plan:
        return
    output = args.output
    partial = output.with_suffix('.partial.zip')
    require(not output.exists() and not partial.exists(), 'Choose a new test archive path')
    require(sha(base_path) == base_hash, 'Baseline archive integrity mismatch')
    output.parent.mkdir(parents=True, exist_ok=True)
    replaced = blocks.keys() | files.keys() | removed | {CHECKS}
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(partial, 'x') as out, ThreadPoolExecutor(WORKERS) as pool:
        for i, member in enumerate(sorted(base.infolist(), key=lambda entry: entry.header_offset), 1):
            if member.filename not in replaced:
                transfer_entry(base, out, member)
            if i % 5000 == 0:
                print(f'Base ZIP: {i} members processed', flush=True)
        for name in removed:
            del expected[name]
        for name, (path, digest) in files.items():
            write_changed(out, name, path, digest, pool)
            expected[name] = digest
        for name, data in blocks.items():
            out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
            expected[name] = sha_bytes(data)
        out.writestr(CHECKS, ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())),
                     compress_type=zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(partial) as archive:
        require(set(archive.namelist()) == expected.keys() | {CHECKS}
                and len(archive.infolist()) == len(expected) + 1 and checksums(archive) == expected,
                'Test ZIP inventory differs')
        for i, (name, digest) in enumerate(expected.items(), 1):
            with archive.open(name) as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest().upper() == digest, f'ZIP entry differs: {name}')
            if i % 5000 == 0:
                print(f'Test ZIP: {i} SHA-256 verified', flush=True)
    digest = sha(partial)
    sizes = dict(zip_bytes=partial.stat().st_size, zip_sha256=digest, sha256_verified_members=len(expected),
                 v10_registries=full_shards, installed=installed, installed_bytes=installed_bytes)
    partial.rename(output)
    with output.with_suffix('.zip.sha256').open('x', encoding='ascii') as sidecar:
        sidecar.write(f'{digest}  {output.name}\n')
    with output.with_name('verification.json').open('xb') as proof:
        proof.write(json_bytes(sizes))
    print(json.dumps(sizes, indent=2), flush=True)


if __name__ == '__main__':
    main()
