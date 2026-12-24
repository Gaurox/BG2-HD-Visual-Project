"""Project the GLSL 1.10 interface, sprite and selection shaders onto a parent archive, r6 or a later revision."""
import json

from build_volume_candidate import BUILD, MOD, RELEASE, ROOT, json_bytes, require, sha_bytes
from prepare_beta2_r6 import OPTIMIZATION, pin

CANDIDATE = RELEASE / 'manifests/shader-glsl110-20261224-v1.json'
BUNDLE = MOD + 'renderer-bundle.json'


def project(parent, metadata):
    """Update metadata in place, after any lot that rewrites the build or optimization manifests."""
    candidate = json.loads(CANDIDATE.read_bytes())

    def read(member):
        return metadata[member] if member in metadata else parent.read(member)

    bundle, build, optimization = (json.loads(read(member)) for member in (BUNDLE, BUILD, OPTIMIZATION))
    for path, item in candidate['shaders'].items():
        member, name = f'bg2hd/renderer/{path}', path.rsplit('/', 1)[1]
        row, = [row for row in bundle['files'] if row['path'] == path]
        require(sha_bytes(read(member)) == row['sha256'] == item['parent_sha256'], f'Parent shader differs: {name}')
        metadata[member] = pin(ROOT / candidate['source'] / name, item['sha256'], item['bytes']).read_bytes()
        row.update(bytes=item['bytes'], sha256=item['sha256'])
    total = sum(row['bytes'] for row in bundle['files'])
    optimization['installed']['renderer_manifest_bytes'] = total
    build['installed_payload']['renderer_manifest_bytes'] = total
    metadata.update({BUNDLE: json_bytes(bundle), BUILD: json_bytes(build), OPTIMIZATION: json_bytes(optimization)})
    return candidate
