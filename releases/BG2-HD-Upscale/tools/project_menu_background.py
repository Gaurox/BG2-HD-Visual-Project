"""Project the menu background redrawn from the classic BG2 frame onto a parent archive (component 120).

Changed: the six GUIBG pages (PVRZ, x2 and x4 atlases) and their six rows of the UI atlas registry.
GUIBG.MOS and UI.MENU stay as they are.
"""
import json

from build_volume_candidate import BUILD, MOD, RELEASE, ROOT, json_bytes, require, sha_bytes
from prepare_beta2_r6 import COMPONENTS, Projection, pin
from project_ui_buttons import REGISTRY

CANDIDATE = RELEASE / 'manifests/menu-background-classic-20261225-v1.json'
STARTUP, LICENSES = MOD + 'startup-loading-release-candidate.json', MOD + 'licenses-and-exclusions.json'


def project(parent, metadata):
    """Update metadata in place; return {member: (path, sha256)} for the `files` argument of write_archive."""
    candidate = json.loads(CANDIDATE.read_bytes())
    component, background = candidate['component_id'], candidate['background']
    projection = Projection(parent, metadata)
    components = projection.read(COMPONENTS)

    for destination, item in candidate['files'].items():
        member = projection.copy_members[component, destination.lower()]
        require(sha_bytes(projection.read(member)) == item['parent_sha256'], f'Unexpected parent asset: {destination}')
        path = pin(ROOT / item['path'], item['sha256'], item['bytes'])
        if destination == REGISTRY:
            old, new = projection.read(member).decode().splitlines(), path.read_text('utf-8').splitlines()
            require([row for row in old if row not in candidate['registry_rows']['previous']] ==
                    [row for row in new if row not in candidate['registry_rows']['new']] and
                    set(candidate['registry_rows']['new']) <= set(new) and len(old) == len(new),
                    'Unexpected registry change')
        row = projection.project_file(component, destination, path, item['sha256'])
        if destination != REGISTRY:
            row.update(source_run=background, model=candidate['model'][str(row['scale'])])
    require(len(projection.files) == len(candidate['files']), 'Incomplete projection')
    mosaic = projection.row(component, 'override/GUIBG.MOS')
    require(mosaic['sha256'].upper() == candidate['mosaic_sha256'], 'Unexpected GUIBG.MOS')

    refresh, = [entry['files'] for entry in projection.runtime['renderer']['startup_loading']['refresh_components']
                if entry['component_id'] == component]
    projection.refresh(component, *[name for name in candidate['files'] if name in refresh])
    build = projection.read_json(BUILD)
    projection.finish(build)
    metadata[BUILD], metadata[COMPONENTS] = json_bytes(build), components

    startup = projection.read_json(STARTUP)
    startup['menu']['selection'] = background + '/manifest.json'
    for atlas in startup['menu']['atlases']:
        item = candidate['files'][atlas['install']]
        atlas.update(path=item['path'], bytes=item['bytes'], sha256=item['sha256'])
    metadata[STARTUP] = json_bytes(startup)

    licenses = projection.read_json(LICENSES)
    row, = [row for row in licenses['licenses'] if 'GUIBG' in row['component']]
    row.clear()
    row.update(candidate['license'])
    metadata[LICENSES] = json_bytes(licenses)
    return projection.files
