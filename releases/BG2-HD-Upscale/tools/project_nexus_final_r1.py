"""Project the Nexus-compatible packaging changes without changing animation frames."""

import io
import json
import mmap
from pathlib import PurePosixPath
import shutil
import struct
import tarfile
import zlib

from build_volume_candidate import DLL, MOD, ROOT, RELEASE, require, sha, sha_bytes, json_bytes
from prepare_beta2_r6 import AREA_PACK, Projection, REGISTRY


SHARED_MEMBER = 'bg2hd/payload/animation-shared-archive/AreaAnimations-X4.zip'
SHARED_DEST = AREA_PACK + 'AreaAnimations-X4.zip'
SOURCE_MEMBER = 'sources/weidu-v249.00.tar.gz'
SOURCE_ROOT = 'sources/weidu-v249.00/'
SOURCE_DIGEST = 'C32725CE34D5B3F9D23094DB79A5EEDE079EAF9E69622306F51B8CD5373B8595'
SOURCE_INVENTORY = MOD + 'weidu-source-inventory.json'
GROUP_DIRECTORY = RELEASE / 'release-inputs/area-animation-grouped-1.0.0-r1'
GROUP_INVENTORY = MOD + 'area-animation-grouped-1.0.0-r1.json'
HEADER = struct.Struct('<8sQII')
ROW = struct.Struct('<6IQQ4I')


def mask_bytes(rect_w, rect_h, edge):
    return (((rect_w + edge - 1) // edge) * ((rect_h + edge - 1) // edge) + 7) // 8 if edge else 0


def group_area(index, registry, archive):
    magic, archive_size, registry_crc, count = HEADER.unpack_from(index)
    require(magic == b'AAX4RUN1' and archive_size == len(archive) and registry_crc == zlib.crc32(registry)
            and count > 0 and len(index) == HEADER.size + ROW.size * count, 'Invalid original animation index')
    data_start = len(index)
    table, payload = bytearray(), bytearray()
    offsets = {}
    referenced_bytes = 0

    def relocate(offset, size, crc):
        nonlocal referenced_bytes
        require(offset <= len(archive) and size <= len(archive) - offset, 'Frame range outside shared archive')
        referenced_bytes += size
        if not size:
            require(crc == 0, 'Nonzero CRC for empty frame payload')
            return 0
        key = offset, size
        if key in offsets:
            new_offset, old_crc = offsets[key]
            require(crc == old_crc, 'Alias has a different CRC')
            return new_offset
        data = archive[offset:offset+size]
        require(zlib.crc32(data) == crc, 'Frame payload CRC differs')
        new_offset = data_start + len(payload)
        offsets[key] = new_offset, crc
        payload.extend(data)
        return new_offset

    for fields in ROW.iter_unpack(index[HEADER.size:]):
        width, height, x, y, w, h, pixels, mask, size, pixel_crc, mask_crc, edge = fields
        require(x <= width and y <= height and w <= width-x and h <= height-y and bool(w) == bool(h)
                and (w or not (x or y or edge)) and (not edge or (4 <= edge <= 64 and not edge & (edge-1)))
                and size % 4 == 0 and (0 < size <= w*h*4 if edge else size == w*h*4),
                'Frame geometry outside runtime contract')
        new_pixels = relocate(pixels, size, pixel_crc)
        new_mask = relocate(mask, mask_bytes(w, h, edge), mask_crc)
        table.extend(ROW.pack(*fields[:6], new_pixels, new_mask, *fields[8:]))
    total = data_start + len(payload)
    require(total <= 128 << 20, 'Grouped archive exceeds runtime limit')
    blob = HEADER.pack(b'AAX4GRP1', total, registry_crc, count) + table + payload
    return blob, count, referenced_bytes, len(payload)


def project_animations(parent, build, metadata, workdir, *, save_groups):
    projection = Projection(parent, metadata)
    require(b'AAX4GRP1' in projection.read(DLL), 'Accepted DLL lacks grouped archive support')
    indexes = {row['area']: row for row in projection.rows.values()
               if row['destination'].startswith(AREA_PACK) and row['destination'].endswith('.index')}
    existing = {row['area']: row for row in projection.rows.values()
                if row['destination'].startswith(AREA_PACK) and row['destination'].endswith('.grouped')}
    require(len(indexes) == 233 and len(existing) == 4 and set(existing) <= set(indexes), 'Unexpected r15 area pack inventory')
    source_path = workdir / 'parent-area-animations.zip'
    with parent.open(SHARED_MEMBER) as source, source_path.open('xb') as target:
        shutil.copyfileobj(source, target, 8 << 20)
    require(sha(source_path) == projection.original[SHARED_MEMBER], 'Shared runtime archive differs from r15 pin')

    if save_groups:
        GROUP_DIRECTORY.mkdir(parents=True, exist_ok=True)
    results = []
    with source_path.open('rb') as source, mmap.mmap(source.fileno(), 0, access=mmap.ACCESS_READ) as archive:
        for area, row in sorted(indexes.items()):
            component = row['component_id']
            index = projection.read(projection.copy_members[component, row['destination'].lower()])
            registry_dest = f'iee-assets/areas/{area}/{REGISTRY}'
            registry = projection.read(projection.copy_members[component, registry_dest.lower()])
            if area in existing:
                group = existing[area]
                data = projection.read(projection.copy_members[component, group['destination'].lower()])
                magic, size, crc, count = HEADER.unpack_from(data)
                require(magic == b'AAX4GRP1' and size == len(data) and crc == zlib.crc32(registry)
                        and count > 0 and len(data) <= 128 << 20, f'{area}: existing grouped archive invalid')
                continue

            blob, frames, referenced, unique = group_area(index, registry, archive)
            digest = sha_bytes(blob)
            path = GROUP_DIRECTORY / f'{area}.grouped'
            if save_groups:
                if path.exists():
                    require(sha(path) == digest, f'{area}: existing generated input differs')
                else:
                    with path.open('xb') as stream:
                        stream.write(blob)
            destination = AREA_PACK + path.name
            member = f"bg2hd/payload/{row['payload_group']}/{path.name}"
            require(member not in projection.original and (component, destination.lower()) not in projection.rows,
                    f'{area}: grouped destination is not new')
            projection.rows[component, destination.lower()] = dict(row, destination=destination,
                source=path.relative_to(ROOT).as_posix(), source_run=GROUP_DIRECTORY.relative_to(ROOT).as_posix(),
                bytes=len(blob), sha256=digest, model='AreaAnimationArchiveGrouped-X2', qa_status='validated')
            projection.add_actions(component, f'COPY_LARGE ~{member}~ ~{destination}~')
            projection.files[member] = path, digest
            projection.refresh(component, destination)
            results.append(dict(area=area, component=component, frames=frames, bytes=len(blob), sha256=digest,
                                index_sha256=sha_bytes(index), registry_sha256=sha_bytes(registry),
                                referenced_bytes=referenced, unique_payload_bytes=unique))

    require(len(results) == 229 and sum(item['frames'] for item in results) == 18131,
            'Unexpected number of converted areas or frames')
    # The accepted DLL detects the .index file before opening the adjacent
    # .grouped. Keep the original marker/index and disable the experimental
    # progressive ZIP-only path, including profiles carried over from r15.
    projection.runtime['owned_ini_keys']['core-steam']['Shaders']['EnableProgressiveAreaAnimation'] = 'false'
    projection.runtime['renderer']['area_animation_runtime'].update(
        archive_layout='AAX4GRP1 grouped per area; original .index retained for detection',
        shared_zip=False, converted_areas=len(results), existing_grouped_areas=len(existing),
        progressive_zip_loader=False)
    del projection.rows[2999, SHARED_DEST.lower()]
    projection.removed.add(SHARED_MEMBER)
    projection.blocks[projection.blocks_by_component[2999]] = ''
    dependency = '  REQUIRE_COMPONENT ~bg2hd/bg2hd.tp2~ ~2999~ @15\n'
    dependency_count = sum(block.count(dependency) for block in projection.blocks)
    require(dependency_count == 234, 'Unexpected number of dependencies on shared archive')
    projection.blocks = [block.replace(dependency, '') for block in projection.blocks]
    components = projection.components['components']
    projection.components['components'] = [component for component in components if component['id'] != 2999]
    for component in projection.components['components']:
        if 2999 in component['depends_on']:
            component['depends_on'].remove(2999)
    projection.finish(build)
    metadata[GROUP_INVENTORY] = json_bytes(dict(schema='bg2hd-grouped-area-r1-v1',
        parent_shared_sha256=projection.original[SHARED_MEMBER], layout='AAX4GRP1', deduplication='per-area offset and size',
        kept_indexes=sorted(indexes), retained_grouped=sorted(existing), raw_area='AR0516', areas=results,
        converted_frames=sum(item['frames'] for item in results), grouped_bytes=sum(item['bytes'] for item in results),
        deduplicated_bytes=sum(item['referenced_bytes']-item['unique_payload_bytes'] for item in results)))
    print(f'Animations: {len(results)} grouped archives, {sum(item["frames"] for item in results)} frames CRC-verified', flush=True)
    return projection.files, projection.removed


def project_weidu(parent, metadata):
    data = parent.read(SOURCE_MEMBER)
    require(sha_bytes(data) == SOURCE_DIGEST, 'Official WeiDU source archive differs')
    entries = []
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        for item in archive.getmembers():
            path = PurePosixPath(item.name)
            require(not path.is_absolute() and path.parts[0] == 'weidu-249.00' and '..' not in path.parts,
                    f'Unexpected WeiDU source path: {item.name}')
            if item.isdir():
                continue
            require(item.isfile() and len(path.parts) > 1, f'Unexpected WeiDU source type: {item.name}')
            member = SOURCE_ROOT + PurePosixPath(*path.parts[1:]).as_posix()
            require(member not in metadata and member not in parent.NameToInfo, 'Duplicate WeiDU source member')
            with archive.extractfile(item) as stream:
                source = stream.read()
            require(len(source) == item.size, 'Truncated WeiDU source file')
            metadata[member] = source
            entries.append(dict(path=member, bytes=len(source), sha256=sha_bytes(source)))
    require(len(entries) == 264, 'Unexpected WeiDU source inventory')
    metadata[SOURCE_INVENTORY] = json_bytes(dict(schema='weidu-corresponding-source-v1',
        upstream_archive_sha256=SOURCE_DIGEST, source_directory=SOURCE_ROOT, files=sorted(entries, key=lambda e: e['path'])))
    member = MOD + 'licenses-and-exclusions.json'
    licenses = json.loads(parent.read(member))
    record, = [entry for entry in licenses['licenses'] if entry['component'].startswith('WeiDU 249.00')]
    record['source_archive'].pop('package_path')
    record['source_archive'].update(package_directory=SOURCE_ROOT, inventory=SOURCE_INVENTORY,
        build_instructions='extracted README.md, sample.Configuration and Makefile; licenses/WEIDU-SOURCE.md')
    metadata[member] = json_bytes(licenses)

    for member in ('licenses/WEIDU-SOURCE.md', 'docs/LICENCES.md'):
        text = parent.read(member).decode('utf-8-sig').replace('sources/weidu-v249.00.tar.gz', SOURCE_ROOT)
        text = text.replace('include this source archive beside', 'include the complete extracted source tree beside')
        text = text.replace('Archive `README.md`', 'Extracted `README.md`')
        text = text.replace('preserved inside the source archive', 'preserved in the extracted source tree')
        text = text.replace('and verified before checksums and ZIP creation.',
                            'and verified before extracting its full source tree and creating the ZIP.')
        metadata[member] = text.encode('utf-8')
    return {SOURCE_MEMBER}
