"""Project the accepted character-creation UI assets into component 120."""

import json
from pathlib import PurePosixPath

from build_volume_candidate import DLL, RELEASE, ROOT, require, sha_bytes
from prepare_beta2_r6 import COMPONENTS, Projection
from project_ui_buttons import REGISTRY, verified


CANDIDATE = RELEASE / 'manifests/ui-chargen-buttons-20261222-release-candidate.json'
COMPONENT = 120


def project(parent, build, metadata):
    plan = json.loads(CANDIDATE.read_bytes())
    require(plan['status'] == 'accepted-for-next-release' and plan['qa']['status'] == 'validated',
            'Character-creation UI candidate is not accepted')
    projection = Projection(parent, metadata)
    require(b'ui-review-atlases.txt' in projection.read(DLL), 'Renderer lacks the UI atlas registry')
    original_components = projection.read(COMPONENTS)
    template = dict(component_label='ui-gameplay-x4', payload_group='ui-gameplay',
                    kind='ui', area='UI', qa_status='validated', scale=4)
    destinations = []
    for row in plan['files']:
        destination = row['destination']
        data = verified(row)
        key = COMPONENT, destination.lower()
        require(row['component_id'] == COMPONENT and destination not in destinations,
                f'Wrong component or duplicate destination: {destination}')
        old = plan['replacements'].get(destination)
        owners = [cid for cid, dest in projection.rows if dest == destination.lower()]
        if old is not None:
            require(owners == [COMPONENT], f'Unexpected owner: {destination}')
            member = projection.copy_members[key]
            baseline = projection.read(member)
            require(sha_bytes(baseline) == old and projection.rows[key]['sha256'].upper() == old,
                    f'Parent UI asset differs: {destination}')
            if destination == REGISTRY:
                require(data.startswith(baseline), 'UI registry no longer preserves the parent pages')
        else:
            require(not owners and key not in projection.copy_members,
                    f'Parent UI destination collision: {destination}')
            member = f"bg2hd/payload/ui-gameplay/{PurePosixPath(destination).name}"
            require(member not in parent.NameToInfo and member not in metadata,
                    f'Parent UI source collision: {member}')
        entry = projection.project_file(COMPONENT, destination, ROOT / row['source'],
                                        row['sha256'], template=template)
        entry.update(source_run=plan['source_run'], model=row['model'], qa_status='validated')
        destinations.append(destination)

    projection.refresh(COMPONENT, *destinations)
    projection.finish(build)
    require(json.loads(metadata[COMPONENTS]) == json.loads(original_components),
            'Unexpected component catalogue change')
    if original_components == parent.read(COMPONENTS):
        del metadata[COMPONENTS]
    else:
        metadata[COMPONENTS] = original_components
    for member, (path, digest) in projection.files.items():
        data = path.read_bytes()
        require(sha_bytes(data) == digest, f'Candidate changed while projecting: {path}')
        metadata[member] = data
    require(len(projection.files) == len(plan['files']), 'Incomplete UI projection')
    build['additional_ui_atlases'] += 1
    build['validated_in_game'] = False
    return plan
