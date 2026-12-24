"""Project the two water and terrain shaders with ASCII comments onto a parent archive, r6 or a later revision."""
import json
import re

from build_volume_candidate import BUILD, MOD, RELEASE, ROOT, json_bytes, require, sha_bytes
from prepare_beta2_r6 import OPTIMIZATION, RUNTIME, pin

CANDIDATE = RELEASE / 'manifests/shader-ascii-20261224-v1.json'
BUNDLE, RECONCILIATION = MOD + 'renderer-bundle.json', MOD + 'release-reconciliation.json'
OPENING = MOD + 'map-opening-release-candidate.json'


def code(data):
    return re.sub(rb'//[^\r\n]*|/\*.*?\*/', b'', data, flags=re.S)


def require_ascii(read, names):
    """Refuse an archive holding a shader that a graphics driver may reject."""
    wrong = [name for name in names if name.lower().endswith('.glsl') and not read(name).isascii()]
    require(not wrong, f'Non-ASCII shaders: {wrong}')


def project(parent, metadata):
    """Update metadata in place, after any lot that rewrites the build, runtime or optimization manifests."""
    candidate = json.loads(CANDIDATE.read_bytes())

    def read(member):
        return metadata[member] if member in metadata else parent.read(member)

    bundle, build, optimization, runtime, reconciliation, opening = (
        json.loads(read(member)) for member in (BUNDLE, BUILD, OPTIMIZATION, RUNTIME, RECONCILIATION, OPENING))
    water = runtime['renderer']['map_water_runtime']
    contracts = water['shader_compatibility'], reconciliation['water']['shader_compatibility']
    for path, item in candidate['shaders'].items():
        member, name = f'bg2hd/renderer/{path}', path.rsplit('/', 1)[1]
        old, new = read(member), pin(ROOT / candidate['source'] / name, item['sha256'], item['bytes']).read_bytes()
        require(new.isascii() and code(new) == code(old), f'Shader code differs: {name}')
        row, = [row for row in bundle['files'] if row['path'] == path]
        source, = [row for row in opening['release_inputs']['water_shaders'] if row['path'].endswith('/' + name)]
        require({row['sha256'], source['sha256']} | {c['shaders'][path] for c in contracts} == {sha_bytes(old)},
                f'Parent shader pin differs: {name}')
        metadata[member] = new
        for record in (row, source):
            record.update(item)
        for contract in contracts:
            contract['shaders'][path] = item['sha256']
    for contract in contracts:
        contract['source'] = candidate['source']
    total = sum(row['bytes'] for row in bundle['files'])
    optimization['installed']['renderer_manifest_bytes'] = total
    build['installed_payload']['renderer_manifest_bytes'] = total
    metadata[RECONCILIATION] = json_bytes(reconciliation)
    water['evidence'].update(bytes=len(metadata[RECONCILIATION]), sha256=sha_bytes(metadata[RECONCILIATION]))
    metadata.update({BUNDLE: json_bytes(bundle), BUILD: json_bytes(build), OPTIMIZATION: json_bytes(optimization),
                     RUNTIME: json_bytes(runtime), OPENING: json_bytes(opening)})
    return candidate
