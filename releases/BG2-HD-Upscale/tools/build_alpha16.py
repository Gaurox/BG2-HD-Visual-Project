"""Build and sync the alpha.16 ZIP using the verified alpha.15 V10/UI candidate."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import zipfile

from build_volume_candidate import (BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, checksums,
                                    installed_sizes, json_bytes, relative, require, sha,
                                    sha_bytes, transfer_entry)
from workspace_paths import get_path


VERSION = '0.1.0-alpha.16'
PARENT = '0.1.0-alpha.15'
RECIPE = 'tools/build_alpha16.py'
MOVIES = ROOT / 'video/.work/vp8-35mbit-all-20261123-v1/verification.json'
SUBTITLES = {'END15FPS': ('end15fps', 'M_E15SUB.lua', True),
             'INTRO15F': ('intro15f', 'M_I15SUB.lua', True),
             'MELISSAN': ('melissan', 'M_MELSUB.lua', False)}
SUBTITLE_GROUP = 'movies-subtitles'
APPROVED = {'movie:default:INTRO', 'movie:default:OUTRO', 'movie:default:END15FPS', 'movie:default:INTRO15F'}
METADATA = ('content', 'components', 'release', 'runtime-compatibility', 'renderer-bundle',
            'movie-release-candidate', 'optimization-release', 'payload-layout', 'release-reconciliation')
DOCS = ('README.md', 'CHANGELOG.md', 'KNOWN_ISSUES.md', 'README_EN.md', 'README_FR.md')


def transform(base, base_sha):
    manifests = {name: json.loads(base.read(MOD+name+'.json')) for name in METADATA}
    release = manifests['release']
    require(release['version'] == PARENT, 'Wrong parent release')
    candidate = json.loads(MOVIES.read_bytes())
    require((candidate['codec'], candidate['target_video_bps'], len(candidate['movies'])) == ('VP8', 3500000, 37),
            'Wrong VP8 candidate')
    incoming = {row['destination']: row for row in candidate['movies']}
    old_movies = manifests['movie-release-candidate']['movies']
    require(len(incoming) == 37 and set(incoming) == {row['destination'] for row in old_movies}, 'Movie inventory differs')
    rows = manifests['content']['entries']
    files = {}
    replacements = []
    by_dest = {row['destination']: row for row in rows if row['component_id'] == 4300}
    require(set(by_dest) == incoming.keys(), 'Movie component inventory differs')
    for old in old_movies:
        new = incoming[old['destination']]
        for field in ('asset_key', 'audio_unchanged', 'frames', 'duration_s'):
            require(new[field] == old[field], f'{field} mismatch: {old["asset_key"]}')
        row = by_dest[new['destination']]
        path = ROOT / new['source']
        require(path.stat().st_size == new['bytes'] and sha(path) == new['sha256'], f'Movie differs: {path}')
        member = f'bg2hd/payload/{row["payload_group"]}/{path.name}'
        require(base.getinfo(member).file_size == row['bytes'], f'Base movie differs: {member}')
        files[member] = path, new['sha256']
        row.update(source=new['source'], source_run=relative(MOVIES.parent), sha256=new['sha256'], bytes=new['bytes'],
                   model='FullHD-VP8-3.5Mbit', qa_status='validated' if new['asset_key'] in APPROVED else 'pending-ingame')
        replacements.append({key: new[key] for key in old})
    movie_manifest = manifests['movie-release-candidate']
    movie_manifest.update(movies=replacements, target_video_bps=3500000, total_bytes=candidate['total_bytes'],
                          ingame_validation='scoped-development')
    copies = []
    for folder, filename, ingame in SUBTITLES.values():
        path = ROOT / f'pipeline/recipes/{folder}-subtitles-20261123-v1' / filename
        digest = sha(path)
        member = f'bg2hd/payload/{SUBTITLE_GROUP}/{filename}'
        target = f'override/{filename}'
        files[member] = path, digest
        copies.append(f'  COPY_LARGE ~{member}~ ~{target}~')
        rows.append(dict(component_id=4300, component_label='cinematics-hd-vp8', payload_group=SUBTITLE_GROUP,
                         kind='movie', area='MOVIES', source=relative(path), source_run=relative(path.parent),
                         destination=target, bytes=path.stat().st_size, sha256=digest, scale=1,
                         model='MovieSubtitleFrameTiming', install_order=4300,
                         qa_status='validated' if ingame else 'pending-ingame', replaces_component_output=False))
    require(sum(row['bytes'] for row in replacements) == candidate['total_bytes'], 'Movie byte count differs')
    component = next(row for row in manifests['components']['components'] if row['id'] == 4300)
    component['payload_groups'].append(SUBTITLE_GROUP)
    component['reason'] = ('VP8 3.5 Mbit/s encodes verified. INTRO, OUTRO, INTRO15F and END15FPS checked in development. '
                           'Broader cinematic coverage and the MELISSAN subtitle retest are pending.')
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    tp2, count = re.subn(r'(?m)^VERSION ~'+re.escape(PARENT)+r'~$', f'VERSION ~{VERSION}~', tp2)
    require(count == 1, 'Missing parent version in TP2')
    sections = re.split(r'(?m)(?=^BEGIN )', tp2)
    index, = [i for i, block in enumerate(sections) if re.search(r'(?m)^  DESIGNATED 4300$', block)]
    movie_copies = dict(COPY.findall(sections[index]))
    require(len(movie_copies) == 37 and set(movie_copies.values()) == incoming.keys(), 'Wrong cinematic copy rules')
    sections[index] = sections[index].rstrip() + '\n' + '\n'.join(copies) + '\n\n'
    release.update(version=VERSION)
    release['blocking_conditions'] = [x.replace('vp8-8mbit', 'vp8-3.5mbit') for x in release['blocking_conditions']]
    release['content_scope']['movies'] = ('37 Full HD WBM, VP8 two-pass target 3.5 Mbit/s, source Vorbis preserved. '
                                          'Subtitle timing corrected for END15FPS, INTRO15F and MELISSAN.')
    release['content_scope']['sprites'] = release['content_scope']['sprites'].split(' Compact V10 sur')[0]
    release['content_scope']['sprites'] += ' All 14,330 HD creature registers stored as IEECSZN V10.'
    manifests['content']['generated_by'] = RECIPE
    installed = manifests['optimization-release']['installed']
    old_install = dict(installed)
    destinations, by_kind = installed_sizes(rows)
    installed.update(destinations=destinations, content_bytes=sum(by_kind.values()), by_kind=by_kind,
                     baseline_content_bytes=old_install['content_bytes'],
                     baseline_renderer_manifest_bytes=old_install['renderer_manifest_bytes'])
    optimization = manifests['optimization-release']
    optimization.update(version=VERSION, parent_version=PARENT, parent_zip_sha256=base_sha)
    optimization['qa_scope'] = 'Scoped development checks; clean game lifecycle and MELISSAN subtitle retest pending.'
    optimization['movies'] = {'codec': 'VP8', 'video_bps': 3500000, 'entries': 37, 'bytes': candidate['total_bytes'],
                              'subtitle_timing': list(SUBTITLES), 'melissan_ingame': 'pending'}
    optimization['changed_rows']['movies'] = 40
    optimization['sprites']['ingame'] = 'full V10 candidate accepted in development'
    reconciliation = manifests['release-reconciliation']
    reconciliation['movies'].update(exact_transcode_qa='scoped-development', subtitle_retime=list(SUBTITLES))
    recon_bytes = json_bytes(reconciliation)
    water = manifests['runtime-compatibility']['renderer']['map_water_runtime']['evidence']
    water.update(bytes=len(recon_bytes), sha256=sha_bytes(recon_bytes))
    blocks = {MOD+name+'.json': json_bytes(data) for name, data in manifests.items()}
    blocks[TP2] = ''.join(sections).encode()
    blocks['BUILD-STATUS.txt'] = f'BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Game lifecycle pending.\n'.encode()
    build = json.loads(base.read(BUILD))
    members = set(base.namelist()) | files.keys()
    build.update(version=VERSION, source_archive_sha256=base_sha, content_entries=len(rows),
                 content_manifest_sha256=sha_bytes(blocks[MOD+'content.json']),
                 archive_payload_files=sum(name.startswith('bg2hd/payload/') for name in members),
                 video_bytes=candidate['total_bytes'], installed_payload=installed, validated_in_game=False)
    blocks[BUILD] = json_bytes(build)
    for name in DOCS:
        blocks[name] = (RELEASE / name).read_bytes()
    destinations = {row['destination'].casefold() for row in rows}
    runtime_bytes = sum(row['bytes'] for row in manifests['renderer-bundle']['files']
                        if row['path'].casefold() not in destinations
                        and row['path'] != 'InfinityEngine-Enhancer.sample.ini')
    return blocks, files, installed['content_bytes'] + runtime_bytes


def write_file(archive, name, path, digest):
    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED if path.suffix == '.wbm' else zipfile.ZIP_DEFLATED
    info.file_size = path.stat().st_size
    info.external_attr = 0o644 << 16
    with path.open('rb') as source, archive.open(info, 'w') as destination:
        shutil.copyfileobj(source, destination, 8 << 20)
    require(sha(path) == digest, f'Input changed: {path}')


def verify_zip(path, expected):
    with zipfile.ZipFile(path) as archive:
        require(set(archive.namelist()) == expected.keys() | {CHECKS}
                and len(archive.infolist()) == len(expected)+1 and checksums(archive) == expected,
                'Archive inventory differs')
        for i, (name, digest) in enumerate(expected.items(), 1):
            with archive.open(name) as stream:
                require(hashlib.file_digest(stream, 'sha256').hexdigest().upper() == digest, f'ZIP entry differs: {name}')
            if i % 5000 == 0:
                print(f'{i} ZIP entries verified', flush=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=('plan', 'build', 'sync'))
    args = cli.parse_args()
    dist = get_path('installer_backup_root', required=True) / 'installateur'
    base_path = (dist / PARENT / 'volume-v10-all-ui-deflate-test-20261123-v1'
                 / f'BG2HD-{PARENT}-windows-local-v10-all-ui-deflate-test.zip')
    target = dist / VERSION / 'volume-20261123-v1' / f'BG2HD-{VERSION}-windows-local-alpha-deflate.zip'
    receipt = target.with_name('verification.json')
    if args.action == 'sync':
        result = json.loads(receipt.read_bytes())
        require(result['version'] == VERSION and result['zip_sha256'] == sha(target), 'The verified ZIP changed')
        sync(target, dist)
        return
    base_sha = base_path.with_suffix('.zip.sha256').read_text(encoding='ascii').split()[0].upper()
    with zipfile.ZipFile(base_path) as base:
        blocks, files, installed = transform(base, base_sha)
        expected = checksums(base)
    print(f'{len(files)} new payload files, {installed} bytes installed', flush=True)
    if args.action == 'plan':
        return
    partial = target.with_suffix('.partial.zip')
    require(not any(path.exists() for path in (target, partial, receipt)), 'Choose a new release run directory')
    require(sha(base_path) == base_sha, 'Parent ZIP SHA-256 differs')
    target.parent.mkdir(parents=True, exist_ok=True)
    replaced = blocks.keys() | files.keys() | {CHECKS}
    with zipfile.ZipFile(base_path) as base, zipfile.ZipFile(partial, 'x') as out:
        for i, info in enumerate(sorted(base.infolist(), key=lambda entry: entry.header_offset), 1):
            if info.filename not in replaced:
                transfer_entry(base, out, info)
            if i % 5000 == 0:
                print(f'{i} parent ZIP entries processed', flush=True)
        for name, (path, digest) in files.items():
            write_file(out, name, path, digest)
            expected[name] = digest
        for name, data in blocks.items():
            out.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
            expected[name] = sha_bytes(data)
        out.writestr(CHECKS, ''.join(f'{digest}  {name}\n' for name, digest in sorted(expected.items())),
                     compress_type=zipfile.ZIP_DEFLATED)
    verify_zip(partial, expected)
    digest = sha(partial)
    result = dict(version=VERSION, zip_bytes=partial.stat().st_size, zip_sha256=digest,
                  installed_bytes=installed, sha256_verified_members=len(expected), subtitle_scripts=3, movies=37)
    partial.rename(target)
    target.with_suffix('.zip.sha256').write_text(f'{digest}  {target.name}\n', encoding='ascii')
    receipt.write_bytes(json_bytes(result))
    print(json.dumps(result, indent=2), flush=True)


def sync(target, dist):
    published = dist / PARENT / 'volume-20261122-v1' / f'BG2HD-{PARENT}-windows-local-alpha-deflate.zip'
    writes = []
    with zipfile.ZipFile(published) as old, zipfile.ZipFile(target) as new:
        for name in METADATA:
            member = MOD+name+'.json'
            for path in (RELEASE/'manifests'/f'{name}.json', RELEASE/member):
                writes.append((path, old.read(member), new.read(member)))
        writes.append((RELEASE/TP2, old.read(TP2), new.read(TP2)))
    for path, before, after in writes:
        current = path.read_bytes()
        require(current.replace(b'\r\n', b'\n') in (before.replace(b'\r\n', b'\n'), after),
                f'Local release changes conflict: {path}')
    for path, _, after in writes:
        temporary = path.with_suffix(path.suffix+'.alpha16-partial')
        with temporary.open('xb') as file:
            file.write(after)
        temporary.replace(path)
    print(f'Manifests and TP2 synchronized to {VERSION}', flush=True)


if __name__ == '__main__':
    main()
