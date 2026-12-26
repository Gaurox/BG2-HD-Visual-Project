"""Project the corrected 30 fps creature sheets onto a parent archive (component 4200).

Lots, oldest first: whole weapons (v3), get-up (v4), damaged intermediates (v5). Each lot ships its sheets and the
widened BAMs they are bound to; a later lot replaces an earlier one. Sheets the last catalogue no longer names leave.
"""
import json
from pathlib import Path
import sys

from build_volume_candidate import BUILD, MOD, RELEASE, ROOT, json_bytes, require, sha_bytes
from prepare_beta2_r6 import COPY, Projection, pin

sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from run_creature_sprite_x2 import read_sealed_catalog_index

LOTS = [RELEASE / f'manifests/creature-sprites-30fps-release-candidate-v{n}.json' for n in (3, 4, 5)]
CANDIDATE = LOTS[-1]
COMPONENT, PREFIX = 4200, 'iee-assets/creature-sprites/'
RECONCILIATION = MOD + 'release-reconciliation.json'


def lots():
    """(last candidate, sheets {name: (path, sha256, bytes)}, BAMs {name: (path, sha256, bytes)})"""
    sheets, bams, last = {}, {}, None
    for path in LOTS:
        candidate = json.loads(path.read_bytes())
        require(last is None or candidate['catalog']['replaces_sha256'] == last['catalog']['sha256'], f'Broken chain: {path}')
        folder = ROOT / candidate['source_folder']
        inventory = json.loads((RELEASE / 'manifests' / candidate['inventory']).read_bytes())
        require(inventory['catalog_sha256'] == candidate['catalog']['sha256'], f'Unexpected inventory: {path}')
        for row in inventory['resources']:
            sheets[row['registry'].lower()] = (folder / 'creature-sprites' / row['registry'], row['registry_sha256'],
                                               row['registry_bytes'])
            if row.get('bam_sha256'):
                bams[row['resref']] = folder / 'override' / f"{row['resref']}.BAM", row['bam_sha256'], row['bam_bytes']
        last = candidate
    return last, sheets, bams


def project(parent, metadata):
    """Update metadata in place; return ({member: (path, sha256)}, removed members)."""
    candidate, sheets, bams = lots()
    projection = Projection(parent, metadata)
    pinned = candidate['catalog']
    catalog = ROOT / candidate['source_folder'] / 'creature-sprites' / pinned['file']
    parsed = read_sealed_catalog_index(pin(catalog, pinned['sha256'], pinned['bytes']), pinned['sha256'])
    shards = {shard['registry'].lower(): shard for shard in parsed['shards']}
    target = PREFIX + catalog.name
    template = dict(projection.row(COMPONENT, target))
    first = json.loads(LOTS[0].read_bytes())['catalog']['replaces_sha256']
    require(template['sha256'].upper() == first, 'Unexpected parent catalogue')

    stale = {destination for component, destination in projection.rows
             if component == COMPONENT and destination.startswith(PREFIX)
             and destination not in shards and destination != target.lower()}
    for destination in stale:
        del projection.rows[COMPONENT, destination]

    def strip(block):
        lines = []
        for line in block.split('\n'):
            match = COPY.fullmatch(line)
            if match and match[2].lower() in stale:
                projection.removed.add(match[1])
            else:
                lines.append(line)
        return '\n'.join(lines)
    projection.replace_actions(COMPONENT, strip)
    require(len(projection.removed) == len(stale), 'Incomplete removal')

    projection.project_file(COMPONENT, target, catalog, pinned['sha256'])
    for destination, shard in shards.items():
        if (COMPONENT, destination) in projection.rows:
            require(projection.row(COMPONENT, destination)['sha256'].upper() == shard['sha256'], f'Unexpected sheet: {destination}')
            continue
        path, digest, size = sheets[Path(destination).name]
        require(digest == shard['sha256'], f'Unexpected digest: {destination}')
        projection.project_file(COMPONENT, shard['registry'], pin(path, digest, size), digest, template=template)
    taken = {row['destination'].lower() for row in projection.rows.values()}
    for resref, (path, digest, size) in sorted(bams.items()):
        destination = f'override/{resref}.BAM'
        require(destination.lower() not in taken, f'Already shipped by another component: {destination}')
        projection.project_file(COMPONENT, destination, pin(path, digest, size), digest, template=template)

    projection.runtime['renderer']['creature_sprite_runtime'].update(
        catalog_sha256=pinned['sha256'], compact_shards=len(shards), qa=candidate['qa']['summary'])
    refresh = [entry for entry in projection.runtime['renderer']['startup_loading']['refresh_components']
               if entry['component_id'] == COMPONENT]
    if refresh:
        projection.refresh(COMPONENT, target)
        for name in [name for name in refresh[0]['files'] if name.lower() in stale]:
            del refresh[0]['files'][name]
    reconciliation = projection.read_json(RECONCILIATION)
    reconciliation['creature_sprites'] = {
        'component_id': COMPONENT, 'catalog_sha256': pinned['sha256'], 'shards': len(shards),
        'animations': len(parsed['animations']), 'widened_bams': len(bams), 'qa': candidate['qa']['summary'],
        'candidates': [path.relative_to(ROOT).as_posix() for path in LOTS]}
    data = json_bytes(reconciliation)
    metadata[RECONCILIATION] = data
    projection.runtime['renderer']['map_water_runtime']['evidence'].update(bytes=len(data), sha256=sha_bytes(data))
    build = projection.read_json(BUILD)
    projection.finish(build)
    metadata[BUILD] = json_bytes(build)
    rows = [row for row in projection.rows.values() if row['component_id'] == COMPONENT]
    require(len(rows) == len(shards) + 1 + len(bams), 'Unexpected component inventory')
    return projection.files, projection.removed
