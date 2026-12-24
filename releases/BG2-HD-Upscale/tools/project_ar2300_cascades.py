"""Project the custom AR2300 cascades onto a parent archive (component 3039), r6 or a later revision."""
import json

from build_volume_candidate import BUILD, RELEASE, ROOT, json_bytes
from prepare_beta2_r6 import Projection, pin

CANDIDATE = RELEASE / 'manifests/ar2300-cascades-release-candidate.json'


def project(parent, metadata):
    """Update metadata in place; return {member: (path, sha256)} for the `files` argument of write_archive."""
    candidate = json.loads(CANDIDATE.read_bytes())
    component = candidate['component_id']
    projection = Projection(parent, metadata)
    template = projection.row(component, 'override/FALL2.BAM')
    for destination, item in candidate['files'].items():
        projection.project_file(component, destination, pin(ROOT / item['path'], item['sha256'], item['bytes']),
                                item['sha256'], template=template)
    projection.refresh(component, *candidate['files'])
    build = projection.read_json(BUILD)
    projection.finish(build)
    metadata[BUILD] = json_bytes(build)
    return projection.files
