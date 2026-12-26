"""Project a renderer DLL without beta leftovers onto a parent archive: the DLL and every pin of it, nothing else."""
import json

from build_volume_candidate import BUILD, DLL, ROOT, RELEASE, json_bytes, require, sha_bytes
from prepare_beta2_r10 import REGISTRY as WATER_REGISTRY, verify_dll_contract
from project_eeex_131 import BUNDLE, OPENING, OPENING_CANDIDATE, OPTIMIZATION, PINNED, RECONCILIATION, RUNTIME

CANDIDATE = RELEASE / 'manifests/renderer-sans-beta-20261226-v2.json'


def project(parent, metadata):
    def current(member):
        return metadata[member] if member in metadata else parent.read(member)

    candidate = json.loads(CANDIDATE.read_bytes())
    renderer, old = candidate['renderer'], candidate['parent_renderer']
    source = ROOT / renderer['path']
    dll = source.read_bytes()
    require((sha_bytes(dll), len(dll)) == (renderer['sha256'], renderer['bytes']), 'Unexpected renderer DLL')
    require(DLL not in metadata and sha_bytes(parent.read(DLL)) == old['sha256'], 'Unexpected parent DLL')
    verify_dll_contract(source, WATER_REGISTRY)
    metadata[DLL] = dll
    previous = sha_bytes(current(OPENING)).encode()
    for member in PINNED:
        data = current(member)
        require(old['sha256'].encode() in data, f'DLL pin absent: {member}')
        metadata[member] = data.replace(old['sha256'].encode(), renderer['sha256'].encode())
    require(previous in metadata[OPENING_CANDIDATE], 'Map opening pin absent')
    metadata[OPENING_CANDIDATE] = metadata[OPENING_CANDIDATE].replace(previous, sha_bytes(metadata[OPENING]).encode())

    bundle = json.loads(metadata[BUNDLE])
    row, = [row for row in bundle['files'] if row['path'] == 'InfinityEngine-Enhancer.dll']
    require(row['bytes'] == old['bytes'], 'Unexpected parent DLL size')
    row['bytes'] = renderer['bytes']
    total = sum(row['bytes'] for row in bundle['files'])
    optimization, build = json.loads(metadata[OPTIMIZATION]), json.loads(metadata[BUILD])
    optimization['installed']['renderer_manifest_bytes'] = total
    build['installed_payload']['renderer_manifest_bytes'] = total
    runtime = json.loads(metadata[RUNTIME])
    contracts = runtime['renderer']
    contracts['active_development_install'].update(bytes=renderer['bytes'], qa_evidence=renderer['evidence'])
    contracts['reproducible_source_build']['output_bytes'] = renderer['bytes']
    contracts['map_water_runtime']['evidence'].update(bytes=len(metadata[RECONCILIATION]),
                                                      sha256=sha_bytes(metadata[RECONCILIATION]))
    metadata.update({BUNDLE: json_bytes(bundle), OPTIMIZATION: json_bytes(optimization), BUILD: json_bytes(build),
                     RUNTIME: json_bytes(runtime)})
    return candidate
