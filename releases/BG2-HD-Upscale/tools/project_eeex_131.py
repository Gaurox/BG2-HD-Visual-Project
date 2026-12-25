"""Project the lot accepting EEex 1.2.0 and 1.3.1 onto a parent archive.

Changed: two installer scripts, their translations and the GUI that pins them, the renderer DLL and every pin of it,
and the accepted versions in both EEex contracts. Includes the lot of project_eeex_version_message.
"""
import json

import project_uninstall_later_mods
from build_volume_candidate import BUILD, DLL, MOD, ROOT, RELEASE, json_bytes, require, sha_bytes
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, verify_dll_contract

CANDIDATE = RELEASE / 'manifests/eeex-131-20261225-v1.json'
CONTRACT, RUNTIME = MOD + 'dependency-bootstrap.json', MOD + 'runtime-compatibility.json'
BUNDLE, OPTIMIZATION = MOD + 'renderer-bundle.json', MOD + 'optimization-release.json'
RECONCILIATION = MOD + 'release-reconciliation.json'
OPENING, OPENING_CANDIDATE = MOD + 'map-opening-install.json', MOD + 'map-opening-release-candidate.json'
PINNED = [BUILD, BUNDLE, OPTIMIZATION, RECONCILIATION, RUNTIME, OPENING, OPENING_CANDIDATE,
          MOD + 'projectile-motion-release-candidate.json']


def project(parent, metadata):
    """Update metadata in place; no other lot may change the installer scripts, the GUI or the DLL."""
    def current(member):
        return metadata[member] if member in metadata else parent.read(member)

    candidate = json.loads(CANDIDATE.read_bytes())
    project_uninstall_later_mods.project(parent, metadata, CANDIDATE)

    renderer, old = candidate['renderer'], candidate['parent_renderer']
    source = ROOT / renderer['path']
    dll = source.read_bytes()
    require((sha_bytes(dll), len(dll)) == (renderer['sha256'], renderer['bytes']), 'Unexpected renderer DLL')
    require(DLL not in metadata and sha_bytes(parent.read(DLL)) == old['sha256'], 'Unexpected parent DLL')
    verify_dll_contract(source, WATER_REGISTRY)
    metadata[DLL] = dll
    for member in PINNED:
        data = current(member)
        require(old['sha256'].encode() in data, f'DLL pin absent: {member}')
        metadata[member] = data.replace(old['sha256'].encode(), renderer['sha256'].encode())

    previous, opening = sha_bytes(parent.read(OPENING)).encode(), sha_bytes(metadata[OPENING]).encode()
    require(previous in metadata[OPENING_CANDIDATE], 'Map opening pin absent')
    metadata[OPENING_CANDIDATE] = metadata[OPENING_CANDIDATE].replace(previous, opening)

    bundle = json.loads(metadata[BUNDLE])
    row, = [row for row in bundle['files'] if row['path'] == 'InfinityEngine-Enhancer.dll']
    require(row['bytes'] == old['bytes'], 'Unexpected parent DLL size')
    row['bytes'] = renderer['bytes']
    total = sum(row['bytes'] for row in bundle['files'])
    optimization, build = json.loads(metadata[OPTIMIZATION]), json.loads(metadata[BUILD])
    optimization['installed']['renderer_manifest_bytes'] = total
    build['installed_payload']['renderer_manifest_bytes'] = total

    accepted = candidate['also_accepted']
    contract, runtime = json.loads(current(CONTRACT)), json.loads(metadata[RUNTIME])
    names = [row['path'] for row in contract['eeex']['detection']['exact_files']]
    for version in accepted:
        require([row['path'] for row in version['exact_files']] == names, 'EEex versions do not list the same files')
    contract['eeex']['also_accepted'] = accepted
    pinned = [row['path'] for row in runtime['eeex']['files']]
    runtime['eeex']['also_accepted'] = [dict(version=version['version'],
        files=[row for name in pinned for row in version['exact_files'] if row['path'] == name]) for version in accepted]
    contracts = runtime['renderer']
    contracts['active_development_install'].update(bytes=renderer['bytes'], qa_evidence=renderer['evidence'])
    contracts['reproducible_source_build']['output_bytes'] = renderer['bytes']
    contracts['frame_pacing']['eeex_version'] = ' / '.join([contract['eeex']['required_version']] +
                                                           [version['version'] for version in accepted])
    contracts['map_water_runtime']['evidence'].update(bytes=len(metadata[RECONCILIATION]),
                                                      sha256=sha_bytes(metadata[RECONCILIATION]))
    metadata.update({BUNDLE: json_bytes(bundle), OPTIMIZATION: json_bytes(optimization), BUILD: json_bytes(build),
                     CONTRACT: json_bytes(contract), RUNTIME: json_bytes(runtime)})
    return candidate
