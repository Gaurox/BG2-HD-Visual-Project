"""Build the private r6 variant with native x4 area animations."""

import argparse
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import struct
import subprocess
import sys
from zipfile import ZIP_STORED, ZipFile, ZipInfo
from zlib import crc32

import numpy as np
from PIL import Image, ImageDraw

from build_volume_candidate import BUILD, COPY, MOD, ROOT, TP2, checksums, installed_sizes, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import AREA_PACK, CONTENT, DIST, OPTIMIZATION, REGISTRY, RUNTIME, write_archive
from project_ar2804_waterfall import verify_ar2804_waterfall_archive
from repack_local_candidate import verify_headers, verify_water_projection


RELEASE = Path(__file__).resolve().parents[1]
PARENT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r6.zip'
OUTPUT = DIST / 'BG2HD-0.1.0-beta.2-windows-local-r6-area-animations-x4.zip'
RECEIPT = RELEASE / 'manifests/local-archive-beta.2-r6-area-animations-x4.json'
SCOPE = MOD + 'beta2-r6-area-animations-x4.json'
HISTORICAL = ROOT / 'pipeline/recipes/area-animation-tiles-20261121-v1'
SOURCES = HISTORICAL / 'run/verify-assets'
MASTERS = ROOT / 'animations/packs-par-zone/animations-release-20261011-v1'
WORK = ROOT / 'build/beta2-r6-area-x4'
NATIVE = WORK / 'native-verification'
NATIVE_TEST = ROOT / 'output/ar2806-night-20261212-v1/build-ninja/iee_tests.exe'
ARCHIVE_NAME = 'AreaAnimations-X4.zip'
ARCHIVE_DEST = AREA_PACK + ARCHIVE_NAME
HEAD = struct.Struct('<8sQII')
ROW = struct.Struct('<6IQQ4I')
LOCAL = struct.Struct('<4s5H3I2H')
AREA_LIMIT = 512 << 20
GROUPED_AREAS = {'AR0309', 'AR2300', 'AR2804', 'AR3017'}
LOOSE_AREA = 'AR0516'


def load(path):
    return json.loads(path.read_bytes())


def member(row):
    return f"bg2hd/payload/{row['payload_group']}/{Path(row['destination']).name}"


def registry_frames(raw, *, to_x4=False):
    magic, version, scale, count, reserved = struct.unpack_from('<8s4I', raw)
    require((magic, scale, reserved) == (b'IEEAAX4\0', 4, 0) and version in (2, 3, 4), 'Invalid area registry')
    output = bytearray(raw)
    offset, frames, scales = 24, {}, set()
    for _ in range(count):
        ref, frame_count, cycles = struct.unpack_from('<8sII', raw, offset)
        ref = ref.rstrip(b'\0').decode('ascii')
        offset += 36
        variant = 0
        if version >= 3:
            variant, = struct.unpack_from('<I', raw, offset + 12)
            offset += 16
        active_scale = 4
        if version == 4:
            active_scale, = struct.unpack_from('<I', raw, offset)
            if to_x4:
                struct.pack_into('<I', output, offset, 4)
            offset += 4
        scales.add(active_scale)
        if variant:
            ref += f'-v{variant}'
        for i in range(frame_count):
            w, h = struct.unpack_from('<II', raw, offset)
            offset += 8
            asset = f'AAX4-{ref}-frame{i:03}.rgba'
            require(asset not in frames and w and h, f'Invalid or repeated registry frame: {asset}')
            frames[asset] = w, h
        for _ in range(2 * cycles):
            entries, = struct.unpack_from('<I', raw, offset)
            offset += 4 * (entries + 1)
    require(offset == len(raw), 'Invalid area registry length')
    require(sum(w*h*64 for w, h in frames.values()) <= AREA_LIMIT, 'Area animation buffer limit exceeded at x4')
    return bytes(output), frames, scales


def index_rows(index, registry, size, kind=b'AAX4RUN1'):
    magic, archive_size, binding, count = HEAD.unpack_from(index)
    require((magic, archive_size, binding) == (kind, size, crc32(registry)), 'Area index binding differs')
    return list(ROW.iter_unpack(index[HEAD.size:HEAD.size + ROW.size * count]))


def mask_bytes(edge, width, height):
    return (((width + edge-1)//edge)*((height + edge-1)//edge)+7)//8 if edge else 0


def decode(stream, row, codec):
    width, height, x, y, w, h, po, mo, size, pixels_crc, mask_crc, edge = row
    stream.seek(po)
    pixels = stream.read(size)
    stream.seek(mo)
    mask = stream.read(mask_bytes(edge, w, h))
    require((crc32(pixels), crc32(mask)) == (pixels_crc, mask_crc), 'Area source frame CRC differs')
    raw = codec(pixels, mask, (0, width, height, x, y, w, h, po), edge)
    return np.frombuffer(raw, np.uint8).reshape(height, width, 4)


def box_x2(frame):
    wide = frame.astype(np.int16)
    rows = (wide[:, ::2] + wide[:, 1::2] + 1) // 2
    return ((rows[::2] + rows[1::2] + 1) // 2).astype(np.uint8)


def retarget_pair(left, right, target):
    """Change the rounded pair mean while retaining the signed detail where possible."""
    old_sum = left + right
    new_sum = np.clip(target * 2 - (old_sum & 1), 0, 510)
    first = np.clip((new_sum + left - right) // 2, np.maximum(0, new_sum-255), np.minimum(255, new_sum))
    return first, new_sum - first


def carry_accepted_pixels(source, target):
    """Retain x4 detail and guarantee the same x2 box projection as the accepted edit."""
    left = source[:, ::2].astype(np.int16)
    right = source[:, 1::2].astype(np.int16)
    rows = (left + right + 1) // 2
    even, odd = retarget_pair(rows[::2], rows[1::2], target.astype(np.int16))
    rows[::2], rows[1::2] = even, odd
    even, odd = retarget_pair(left, right, rows)
    final = np.empty_like(source)
    final[:, ::2], final[:, 1::2] = even, odd
    require(np.array_equal(box_x2(final), target), 'The x4 edit no longer reproduces the accepted x2 pixels')
    unchanged = np.all(box_x2(source) == target, axis=2)
    require(np.array_equal(final[unchanged.repeat(2, 0).repeat(2, 1)],
                           source[unchanged.repeat(2, 0).repeat(2, 1)]), 'Pixels outside the accepted edit changed')
    return final


def butterfly_recipes():
    batches = ROOT / 'animations/batches'
    upper_path = batches / 'ar0309-butrfly-cage-20261206-v1/stage.py'
    lower_path = batches / 'ar0309-butrfly-cage-lower-20261206-v1/stage.py'
    upper, lower = runpy.run_path(str(upper_path)), runpy.run_path(str(lower_path))
    return upper, lower


def mask_butterfly(source, rails, shift):
    coverage = Image.new('L', (768, 768))
    draw = ImageDraw.Draw(coverage)
    for polygon in rails:
        draw.polygon(polygon, fill=255)
    visibility = 255 - np.asarray(coverage.resize(source.shape[:2][::-1], Image.Resampling.BOX), dtype=np.uint16)
    frame = source.copy()
    if shift:
        require(not frame[:, :shift, 3].any(), 'Butterfly phase would be cropped')
        frame[:, :-shift] = source[:, shift:]
        frame[:, -shift:] = 0
    before = int(frame[:, :, 3].sum())
    frame[:, :, 3] = (frame[:, :, 3].astype(np.uint16) * visibility + 127) // 255
    frame[frame[:, :, 3] == 0] = 0
    require(before and frame[:, :, 3].any()
            and not frame[:, :, 3][visibility == 0].any(), 'The x4 butterfly does not respect the cage mask')
    return frame


def source_asset(asset):
    return asset.replace('AAX4-OH73NECR-', 'AAX4-OHHNECR-').replace('AAX4-BUTRFLY-v1-', 'AAX4-BUTRFLY-').replace(
        'AAX4-BUTRFLY-v2-', 'AAX4-BUTRFLY-')


def project_areas(base, shared):
    from io import BytesIO

    recipe = runpy.run_path(str(ROOT / 'pipeline/recipes/area-animation-x2-20261122-v1/build.py'))
    codec, encode = recipe['tiles'].decode_frame, recipe['encode']
    upper, lower = butterfly_recipes()
    content = json.loads(base.read(CONTENT))
    rows = {r['destination']: r for r in content['entries'] if r['kind'] == 'area-animation'}
    areas = sorted(dest.split('/')[-2] for dest in rows if dest.endswith('/' + REGISTRY))
    require(len(areas) == 234, 'Unexpected number of r6 decor animation areas')
    old_path = SOURCES / 'area-animation-pack' / ARCHIVE_NAME
    old_size = old_path.stat().st_size
    corrections = {'AR0309': 0, 'AR2300': 0, 'AR2804': 0, 'AR3017': 0}
    verify_rows, areas_projected = set(), {}
    catalog = []
    with old_path.open('rb') as original, ZipFile(shared, 'a', ZIP_STORED) as target:
        for area in areas:
            reference = NATIVE / 'reference/areas' / area
            reference.mkdir(parents=True, exist_ok=True)
            prefix = f'iee-assets/areas/{area}/'
            reg_dest = prefix + REGISTRY
            idx_dest = AREA_PACK + area + '.index'
            manifest_dest = prefix + 'manifest.json'
            r6_registry = base.read(member(rows[reg_dest]))
            registry, current_frames, scales = registry_frames(r6_registry, to_x4=True)
            require(scales == ({2, 4} if area == LOOSE_AREA else {2}), f'Unexpected r6 source scale in {area}')
            historical_registry = (SOURCES / 'areas' / area / REGISTRY).read_bytes()
            _, x4_frames, _ = registry_frames(historical_registry)
            historical_index = (SOURCES / 'area-animation-pack' / (area + '.index')).read_bytes()
            x4_rows = dict(zip(x4_frames, index_rows(historical_index, historical_registry, old_size), strict=True))
            historical_manifest = load(MASTERS / area / 'manifest.json')
            history = {f['asset']: f for resource in historical_manifest['resources'] for f in resource['frames']}
            manifest = json.loads(base.read(member(rows[manifest_dest])))
            for resource in manifest['resources']:
                resource['scale'] = 4
            frames = {f['asset']: f for resource in manifest['resources'] for f in resource['frames']}
            require(tuple(frames) == tuple(current_frames), f'Frame order differs in {area}')
            grouped = area in GROUPED_AREAS
            if grouped:
                grouped_data = base.read(member(rows[AREA_PACK + area + '.grouped']))
                parent_rows = index_rows(grouped_data, r6_registry, len(grouped_data), b'AAX4GRP1')
                parent_stream = BytesIO(grouped_data)
                require(len(parent_rows) == len(frames), f'Incomplete r6 grouped area: {area}')
            table = []
            for i, (asset, (w, h)) in enumerate(current_frames.items()):
                original_name = source_asset(asset)
                historic = x4_rows[original_name]
                require((w*4, h*4) == historic[:2] and history[original_name]['logical_size_x1'] == [w, h],
                        f'Master dimensions differ: {area}/{asset}')
                digest = history[original_name]['sha256']
                result = None
                if area == LOOSE_AREA:
                    native = decode(original, historic, codec)
                    current = base.read(member(rows[prefix+asset]))
                    projected = native.tobytes() if len(current) == native.nbytes else box_x2(native).tobytes()
                    require(projected == current, f'The native x4 master changes the r6 {area} occlusion: {asset}')
                if grouped:
                    source = decode(original, historic, codec)
                    selected = decode(parent_stream, parent_rows[i], codec)
                    if area == 'AR0309' and original_name != asset:
                        is_upper = '-v1-' in asset
                        frame_id = int(asset.rsplit('frame', 1)[1].split('.')[0])
                        # The 30 FPS timeline interleaves the 18 originals and 18 interpolations.
                        phase = 2 * (frame_id % 18) + frame_id // 18
                        recipe_record = upper if is_upper else lower
                        shift = 2 * upper['PHASE_LEFT_X2'].get(phase, 0) if is_upper else 0
                        result = mask_butterfly(source, recipe_record['FRONT_RAILS'], shift)
                        error = np.abs(box_x2(result)[..., 3].astype(np.int16) - selected[..., 3].astype(np.int16))
                        require(float(error.mean()) < 2, f'Butterfly alpha diverges from r6: {asset}')
                    elif not np.array_equal(box_x2(source), selected):
                        require((area == 'AR2300' and '-FALL2-' in asset) or
                                (area == 'AR2804' and '-AM28ADD-' in asset), f'Unexpected r6 edit in {area}/{asset}')
                        result = carry_accepted_pixels(source, selected)
                if result is not None:
                    corrections[area] += 1
                    raw = result.tobytes()
                    digest, rect, edge, bitmap, packed = encode((sha_bytes(raw).lower(), raw, (w*4, h*4)))
                    name = f'r6-x4/{area}/{asset}'
                    pixels, mask = name + '.pixels', name + '.mask'
                    for part, data in ((pixels, packed), (mask, bitmap)):
                        item = ZipInfo(part)
                        target.writestr(item, data)
                    table.append((rect, target.getinfo(pixels), target.getinfo(mask), edge))
                    (reference / asset).write_bytes(raw)
                    reference_name = asset
                else:
                    table.append(historic)
                    verify_rows.add(historic)
                    master = MASTERS / area / original_name
                    require(master.stat().st_size == w*h*64, f'Master RGBA size differs: {master}')
                    reference_name = Path(os.path.relpath(master, reference)).as_posix()
                require(not any(c.isspace() for c in reference_name), 'Whitespace in native frame catalog')
                catalog.append(f'{area} {reference_name} {w*4} {h*4}\n')
                frames[asset].pop('physical_size_x2', None)
                frames[asset].update(physical_size_x4=[w*4,h*4], bytes=w*h*64, sha256=digest.lower())
            manifest.update(scale=4, registry_version=4, registry_sha256=sha_bytes(registry).lower(),
                            registry_bytes=len(registry), raw_bytes=sum(f['bytes'] for f in frames.values()))
            areas_projected[area] = (registry, manifest, table, reg_dest, idx_dest, manifest_dest)
    require(corrections == {'AR0309': 72, 'AR2300': 12, 'AR2804': 14, 'AR3017': 0},
            f'Unexpected r6 correction inventory: {corrections}')
    real_size = shared.stat().st_size

    def offset(stream, info):
        stream.seek(info.header_offset)
        raw = LOCAL.unpack(stream.read(LOCAL.size))
        require(raw[0] == b'PK\x03\x04' and raw[3] == ZIP_STORED, 'Appended area data must be stored')
        return stream.tell() + raw[-2] + raw[-1]

    outputs = {}
    with shared.open('rb') as stream:
        for area, (registry, manifest, table, reg_dest, idx_dest, manifest_dest) in areas_projected.items():
            new_rows = []
            for item in table:
                if len(item) == 4:
                    rect, pixels, mask, edge = item
                    item = (*rect, offset(stream, pixels), offset(stream, mask), pixels.file_size, pixels.CRC, mask.CRC, edge)
                    verify_rows.add(item)
                new_rows.append(ROW.pack(*item))
            raw_index = HEAD.pack(b'AAX4RUN1', real_size, crc32(registry), len(table)) + b''.join(new_rows)
            outputs.update({reg_dest: registry, idx_dest: raw_index, manifest_dest: json_bytes(manifest)})
            test_path = NATIVE / 'trial/areas' / area / REGISTRY
            test_path.parent.mkdir(parents=True, exist_ok=True)
            test_path.write_bytes(registry)
            test_index = NATIVE / 'trial/area-animation-pack' / (area + '.index')
            test_index.parent.mkdir(parents=True, exist_ok=True)
            test_index.write_bytes(raw_index)
        for row in sorted(verify_rows, key=lambda row: row[6]):
            _, _, _, _, w, h, po, mo, size, pixels_crc, mask_crc, edge = row
            stream.seek(po)
            require(po + size <= real_size and crc32(stream.read(size)) == pixels_crc, 'Invalid x4 frame pixels')
            length = mask_bytes(edge, w, h)
            if length:
                stream.seek(mo)
                require(mo + length <= real_size and crc32(stream.read(length)) == mask_crc, 'Invalid x4 tile mask')
    print(f'{len(areas)} areas and {len(verify_rows)} unique frame rows verified; native x4 edits: {corrections}', flush=True)
    (NATIVE / 'catalog.txt').write_text(''.join(catalog), encoding='ascii')
    return outputs, content, corrections


def decorate(base, outputs, content, corrections, shared):
    metadata = {}
    removed = set()
    changed = {}
    runtime = json.loads(base.read(RUNTIME))
    refresh = runtime['renderer']['startup_loading']['refresh_components']
    refresh_by_id = {entry['component_id']: entry['files'] for entry in refresh}
    assets_by_id = {}
    changed_destinations = {}
    loose_prefix = f'iee-assets/areas/{LOOSE_AREA}/'
    loose_registry = next(row for row in content['entries'] if row['destination'] == loose_prefix+REGISTRY)
    loose_index = dict(loose_registry, destination=AREA_PACK+LOOSE_AREA+'.index')
    content['entries'].append(loose_index)
    for row in content['entries']:
        dest = row['destination']
        if row['kind'] != 'area-animation':
            continue
        if (dest.startswith(AREA_PACK) and dest.endswith('.grouped')) or (dest.startswith(loose_prefix) and dest.endswith('.rgba')):
            removed.add(member(row))
            refresh_by_id.get(row['component_id'], {}).pop(dest, None)
            continue
        if dest in outputs:
            raw = outputs[dest]
            size, digest = len(raw), sha_bytes(raw)
            metadata[member(row)] = raw
        elif dest == ARCHIVE_DEST:
            size, digest = shared.stat().st_size, sha(shared)
            changed[member(row)] = shared, digest
        else:
            continue
        row.update(scale=4, bytes=size, sha256=digest, model='AreaAnimationArchive-X4')
        changed_destinations[dest] = digest
        if dest == ARCHIVE_DEST or dest.endswith(('.registry', '.index')):
            assets_by_id.setdefault(row['component_id'], {})[dest] = digest
    content['entries'] = [row for row in content['entries'] if member(row) not in removed]
    metadata[CONTENT] = json_bytes(content)
    tp2 = base.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
    for source, dest in COPY.findall(tp2):
        if source in removed:
            tp2 = tp2.replace(f'  COPY_LARGE ~{source}~ ~{dest}~\n', '')
    anchor = f"  COPY_LARGE ~{member(loose_registry)}~ ~{loose_registry['destination']}~\n"
    require(tp2.count(anchor) == 1, 'AR0516 install section differs')
    tp2 = tp2.replace(anchor, '  MKDIR ~iee-assets/area-animation-pack~\n' + anchor +
                      f"  COPY_LARGE ~{member(loose_index)}~ ~{loose_index['destination']}~\n")
    metadata[TP2] = tp2.encode()
    for component, files in sorted(assets_by_id.items()):
        if component in refresh_by_id:
            refresh_by_id[component].update(files)
        else:
            refresh.append(dict(component_id=component, files=files))
    refresh.sort(key=lambda item: (item['component_id'] != 2999, item['component_id']))
    runtime['renderer']['area_animation_runtime'].update(stored_scale=4, variant='r6-area-animations-x4')
    metadata[RUNTIME] = json_bytes(runtime)
    scope = dict(parent_revision='r6', scale=4, historical_source_sha256=load(HISTORICAL/'results.json')['tiled_zip_sha256'].upper(),
                 areas=234, native_edits=corrections, updated_destinations=changed_destinations, removed_members=sorted(removed))
    metadata[SCOPE] = json_bytes(scope)
    count, kinds = installed_sizes(content['entries'])
    totals = dict(destinations=count, by_kind=kinds, content_bytes=sum(kinds.values()))
    optimization = json.loads(base.read(OPTIMIZATION))
    optimization['installed'].update(totals)
    metadata[OPTIMIZATION] = json_bytes(optimization)
    build = json.loads(base.read(BUILD))
    build['installed_payload'].update(totals)
    build.update(area_animation_variant='x4', source_archive_sha256=load(RELEASE/'manifests/local-archive-beta.2-r6.json')['archive']['sha256'],
                 validated_in_game=False, content_entries=len(content['entries']),
                 content_manifest_sha256=sha_bytes(metadata[CONTENT]), archive_payload_files=build['archive_payload_files']-len(removed)+1)
    metadata[BUILD] = json_bytes(build)
    metadata['BUILD-STATUS.txt'] = b'BG2 HD Visual Project 0.1.0-beta.2 r6 - x4 area animations variant\nBETA LOCALE. Steam lifecycle pending.\n'
    return metadata, changed, removed


def verify_variant(path):
    with ZipFile(PARENT) as parent, ZipFile(path) as variant:
        verify_ar2804_waterfall_archive(parent)
        original, expected = checksums(parent), checksums(variant)
        scope = json.loads(variant.read(SCOPE))
        build = json.loads(variant.read(BUILD))
        require(build['revision'] == 'r6' and build['area_animation_variant'] == 'x4' and scope['scale'] == 4,
                'Unexpected area animation variant')
        require(build['source_archive_sha256'] == load(RELEASE/'manifests/local-archive-beta.2-r6.json')['archive']['sha256'],
                'x4 variant parent differs from r6')
        rows = {r['destination']: r for r in json.loads(variant.read(CONTENT))['entries'] if r['kind'] == 'area-animation'}
        original_rows = {r['destination']: r for r in json.loads(parent.read(CONTENT))['entries'] if r['kind'] == 'area-animation'}
        stock = {BUILD, CONTENT, RUNTIME, TP2, OPTIMIZATION, SCOPE, 'BUILD-STATUS.txt'}
        allowed = stock | {member(rows[dest]) for dest in scope['updated_destinations']}
        difference = {name for name, digest in expected.items() if original.get(name) != digest}
        require(difference <= allowed and set(original) - expected.keys() == set(scope['removed_members']),
                'Content outside the decor animation projection changed')
        replaced = {AREA_PACK+area+'.grouped' for area in GROUPED_AREAS} | {
            dest for dest in original_rows if dest.startswith(f'iee-assets/areas/{LOOSE_AREA}/') and dest.endswith('.rgba')}
        require(set(original_rows) - rows.keys() == replaced, 'The x4 projection removed unrelated files')
        runtime = json.loads(variant.read(RUNTIME))['renderer']['startup_loading']['refresh_components']
        by_component = {entry['component_id']: entry['files'] for entry in runtime}
        raw_zip_size = variant.getinfo(member(rows[ARCHIVE_DEST])).file_size
        tp2 = variant.read(TP2).decode('utf-8-sig').replace('\r\n', '\n')
        rules = set(COPY.findall(tp2))
        require(not any(name in scope['removed_members'] for name, dest in rules), 'WeiDU still references x2 grouped data')
        for dest, digest in scope['updated_destinations'].items():
            row = rows[dest]
            require(row['scale'] == 4 and row['sha256'] == digest == expected[member(row)] and
                    (member(row), dest) in rules, f'x4 asset has no valid installation rule: {dest}')
            if dest == ARCHIVE_DEST or dest.endswith(('.registry', '.index')):
                require(by_component[row['component_id']].get(dest) == digest, f'x4 upgrade pin missing: {dest}')
        areas = [dest.split('/')[-2] for dest in rows if dest.endswith('/'+REGISTRY)]
        require(len(areas) == scope['areas'] == 234, 'Area count differs from r6')
        for area in areas:
            prefix = f'iee-assets/areas/{area}/'
            registry = variant.read(member(rows[prefix+REGISTRY]))
            original_registry = parent.read(member(original_rows[prefix+REGISTRY]))
            expected_registry, _, _ = registry_frames(original_registry, to_x4=True)
            require(registry == expected_registry, f'Non-scale registry data changed: {area}')
            _, frames, scales = registry_frames(registry)
            table = index_rows(variant.read(member(rows[AREA_PACK+area+'.index'])), registry, raw_zip_size)
            require(scales == {4} and len(frames) == len(table) and
                    all((w*4, h*4) == record[:2] and record[6]+record[8] <= raw_zip_size
                        for (w, h), record in zip(frames.values(), table)), f'Invalid x4 runtime geometry: {area}')
        verify_headers(variant, expected)
        verify_water_projection(variant, {}, expected)
    print('BETA2_R6_AREA_X4=PASSED', flush=True)


def package():
    parent = load(RELEASE / 'manifests/local-archive-beta.2-r6.json')
    proof = load(HISTORICAL / 'results.json')
    historical = SOURCES / 'area-animation-pack' / ARCHIVE_NAME
    partial = OUTPUT.with_suffix('.partial.zip')
    sidecar = OUTPUT.with_suffix('.zip.sha256')
    require(not any(path.exists() for path in (OUTPUT, partial, RECEIPT, sidecar)), 'Choose a new x4 destination')
    require(sha(PARENT) == parent['archive']['sha256'], 'Parent r6 digest differs')
    require(sha(historical) == proof['tiled_zip_sha256'].upper(), 'Historical x4 source digest differs')
    shared = NATIVE / 'trial/area-animation-pack' / ARCHIVE_NAME
    shared.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(historical, shared)
    with ZipFile(PARENT) as base:
        outputs, content, corrections = project_areas(base, shared)
        subprocess.run([str(NATIVE_TEST), '--verify-area-animation-archive', str(NATIVE/'trial'),
                        str(NATIVE/'reference'), str(NATIVE/'catalog.txt')], check=True)
        metadata, changed, removed = decorate(base, outputs, content, corrections, shared)
        expected = {name: digest for name, digest in checksums(base).items() if name not in removed}
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        expected.update({name: value[1] for name, value in changed.items()})
        write_archive(base, partial, expected, metadata, changed)
    subprocess.run(['pwsh', '-NoProfile', '-File', str(RELEASE/'tools/Test-BG2HD-Phase6BPackage.ps1'),
                    '-ArchivePath', str(partial)], check=True)
    digest = sha(partial)
    record = dict(parent, area_animation_variant='x4', parent_archive_sha256=parent['archive']['sha256'],
                  builder='tools/prepare_beta2_r6_area_x4.py')
    record['archive'] = dict(path=OUTPUT.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected)+1,
                             content_entries=len(json.loads(metadata[CONTENT])['entries']))
    record['qualification'] = dict(packaged_payload='Phase6B and 234 native x4 area contracts verified',
                                   packaged_steam_lifecycle='pending', public_distribution='blocked')
    partial.rename(OUTPUT)
    with sidecar.open('x', encoding='ascii') as out:
        out.write(f'{digest}  {OUTPUT.name}\n')
    with RECEIPT.open('xb') as out:
        out.write(json_bytes(record))
    print(f'{OUTPUT.name}: {digest}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', type=Path)
    args = parser.parse_args()
    if args.verify:
        verify_variant(args.verify)
    else:
        package()
